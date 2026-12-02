import inspect
import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any, Literal

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field
from sse_starlette.sse import EventSourceResponse

from arthalens_api.auth import AuthError, Principal, verify_token
from arthalens_api.config import Settings
from arthalens_api.engine.answer import chunk_citation
from arthalens_api.tracing import create_langfuse


@dataclass
class Services:
    retriever: Any
    engine: Any
    audit: Any
    llm_name: str
    close: Any = None
    documents: Any = None  # DocumentLinks
    matrix: Any = None  # MatrixRunner
    matrix_store: Any = None  # MatrixStore
    companies: Any = None  # async (isins | None) -> list[Row]


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=5, ge=1, le=20)


class MatrixColumnIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    label: str = Field(min_length=1, max_length=120)
    kind: Literal["question", "metric"]
    prompt: str | None = Field(default=None, max_length=500)
    metric: str | None = Field(default=None, max_length=80)
    basis: Literal["standalone", "consolidated"] | None = None
    fiscal_period: str | None = Field(default=None, pattern=r"^FY\d{4}(-(Q[1-4]|H[12]|9M))?$")
    op: Literal["value", "yoy", "qoq", "change"] | None = None


class MatrixRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    isins: list[str] = Field(min_length=1, max_length=10)
    columns: list[MatrixColumnIn] = Field(min_length=1, max_length=8)
    as_of: date | None = None


class DevTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tenant_id: uuid.UUID | None = None


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=1000)
    as_of: date | None = None


async def build_services(settings: Settings) -> Services:
    """Real wiring: asyncpg pool as arthalens_app, Qdrant, sandbox, Gemini or the stand-in."""
    import asyncpg

    from arthalens_api.audit import AuditWriter, fact_catalog
    from arthalens_api.engine.answer import AnswerEngine
    from arthalens_api.engine.entities import GROUP_ALIASES, EntityResolver, load_listed_companies
    from arthalens_api.engine.facts import PostgresFacts
    from arthalens_api.engine.llm import ExtractiveLLM, GeminiLLM
    from arthalens_api.engine.retrieval import Retriever
    from arthalens_api.engine.sandbox import Sandbox

    pool = await asyncpg.create_pool(
        host=settings.postgres_host,
        port=settings.postgres_port,
        user="arthalens_app",
        password=settings.arthalens_app_password.get_secret_value(),
        database=settings.postgres_db,
        min_size=1,
        max_size=5,
    )
    key = settings.gemini_api_key.get_secret_value()
    llm: Any = GeminiLLM(key, settings.gemini_model) if key else ExtractiveLLM()
    retriever = Retriever.from_settings(settings)
    audit = AuditWriter(pool.acquire)
    resolver = EntityResolver(GROUP_ALIASES, load_listed_companies(settings.listed_companies_csv))
    engine = AnswerEngine(
        retriever, Sandbox(PostgresFacts(pool)), llm, fact_catalog(pool), audit, resolver
    )
    from arthalens_api.documents import DocumentLinks
    from arthalens_api.engine.matrix import MatrixRunner, MatrixStore, Row
    from arthalens_api.storage import create_s3_client

    links = DocumentLinks(pool.acquire, create_s3_client(settings), settings.s3_bucket)
    facts = PostgresFacts(pool)

    async def companies(isins: set[str] | None = None) -> list[Row]:
        rows = await pool.fetch("SELECT isin, name FROM companies ORDER BY name")
        return [Row(r["isin"], r["name"]) for r in rows if isins is None or r["isin"] in isins]

    return Services(
        retriever,
        engine,
        audit,
        llm.name,
        close=pool.close,
        documents=links,
        matrix=MatrixRunner(engine, Sandbox(facts), facts, concurrency=2),
        matrix_store=MatrixStore(),
        companies=companies,
    )


def create_app(settings: Settings | None = None, services: Services | None = None) -> FastAPI:
    settings = settings or Settings()
    bearer = HTTPBearer(auto_error=False)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.langfuse = create_langfuse(settings)
        if app.state.services is None:
            app.state.services = await build_services(settings)
        yield
        close = app.state.services.close
        if close is not None:
            await close()
        if app.state.langfuse is not None:
            app.state.langfuse.shutdown()

    app = FastAPI(title="ArthaLens API", lifespan=lifespan)
    app.state.services = services

    def principal(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> Principal:
        if credentials is None:
            raise HTTPException(401, "missing bearer token")
        try:
            return verify_token(credentials.credentials, settings.jwt_secret.get_secret_value())
        except AuthError as error:
            raise HTTPException(401, str(error)) from error

    async def record(request: Request, event: dict[str, Any]) -> None:
        result = request.app.state.services.audit(event)
        if inspect.isawaitable(result):
            await result

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/search")
    async def search(
        body: SearchRequest, request: Request, who: Annotated[Principal, Depends(principal)]
    ) -> dict[str, Any]:
        import asyncio

        request_id = uuid.uuid4()
        base = {"request_id": request_id, "tenant_id": who.tenant_id, "actor": who.subject}
        await record(request, base | {"event_type": "query", "payload": {"search": body.query}})
        result = await asyncio.to_thread(
            request.app.state.services.retriever.search, body.query, who.tenant_id, body.limit
        )
        hits = [
            {
                "citation": chunk_citation(h),
                "text": h["text"],
                "doc_type": h.get("doc_type"),
                "isin": h.get("isin"),
                "page": h["page"],
                "s3_key": h.get("s3_key"),
            }
            for h in result.hits
        ]
        await record(
            request,
            base
            | {"event_type": "retrieval", "payload": {"chunks": [h["citation"] for h in hits]}},
        )
        return {
            "request_id": str(request_id),
            "hits": hits,
            "reranked": result.reranked,
            "expanded_query": result.expanded_query,
        }

    @app.get("/v1/documents/{doc_id}/url")
    async def document_url(
        doc_id: str, request: Request, who: Annotated[Principal, Depends(principal)]
    ) -> dict[str, Any]:
        try:
            link = await request.app.state.services.documents.presign(doc_id, who.tenant_id)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        if link is None:  # invisible to this tenant and missing look the same
            raise HTTPException(404, "document not found")
        await record(
            request,
            {
                "request_id": uuid.uuid4(),
                "tenant_id": who.tenant_id,
                "actor": who.subject,
                "event_type": "retrieval",
                "payload": {"document": link.doc_id, "presigned": True},
            },
        )
        return {
            "doc_id": link.doc_id,
            "url": link.url,
            "expires_in": link.expires_in,
            "company": link.company,
            "doc_type": link.doc_type,
            "fiscal_year": link.fiscal_year,
        }

    @app.get("/v1/companies")
    async def list_companies(
        request: Request, who: Annotated[Principal, Depends(principal)]
    ) -> list[dict[str, str]]:
        rows = await request.app.state.services.companies(None)
        return [{"isin": r.isin, "name": r.name} for r in rows]

    @app.post("/v1/matrix")
    async def matrix(
        body: MatrixRequest, request: Request, who: Annotated[Principal, Depends(principal)]
    ) -> EventSourceResponse:
        from arthalens_api.engine.matrix import Column, MatrixError, validate_matrix

        services = request.app.state.services
        wanted = list(dict.fromkeys(body.isins))
        rows = await services.companies(set(wanted))
        if len(rows) != len(wanted):
            raise HTTPException(422, "matrix rows must be indexed companies")
        rows.sort(key=lambda r: wanted.index(r.isin))
        columns = [Column(**c.model_dump()) for c in body.columns]
        try:
            validate_matrix(rows, columns)
        except MatrixError as error:
            raise HTTPException(422, str(error)) from error
        as_of = body.as_of or date.today()
        matrix_id = uuid.uuid4()

        async def stream() -> AsyncIterator[dict[str, str]]:
            cells: dict[str, Any] = {}
            async for event in services.matrix.run(
                rows, columns, who.tenant_id, as_of, matrix_id, who.subject
            ):
                if event["type"] == "cell":
                    cells[f"{event['row']}|{event['col']}"] = event
                else:
                    services.matrix_store.put(
                        matrix_id,
                        who.subject,
                        {
                            "matrix_id": str(matrix_id),
                            "as_of": as_of.isoformat(),
                            "actor": who.subject,
                            "model": services.llm_name,
                            "rows": [{"isin": r.isin, "name": r.name} for r in rows],
                            "columns": [c.model_dump() for c in body.columns],
                            "cells": cells,
                        },
                    )
                yield {"event": event["type"], "data": json.dumps(event, default=str)}

        return EventSourceResponse(stream())

    @app.post("/v1/matrix/{matrix_id}/export")
    async def export_matrix(
        matrix_id: uuid.UUID, request: Request, who: Annotated[Principal, Depends(principal)]
    ) -> Response:
        from arthalens_api.export import build_workbook

        result = request.app.state.services.matrix_store.get(matrix_id, who.subject)
        if result is None:  # unknown, expired, or someone else's
            raise HTTPException(404, "matrix not found")
        await record(
            request,
            {
                "request_id": uuid.uuid4(),
                "tenant_id": who.tenant_id,
                "actor": who.subject,
                "event_type": "response",
                "payload": {"export": str(matrix_id), "format": "xlsx"},
            },
        )
        data = build_workbook(result, settings.app_base_url)
        name = f"arthalens-matrix-{result['as_of']}.xlsx"
        return Response(
            data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{name}"'},
        )

    if settings.app_env == "dev":

        @app.post("/v1/dev/token")
        def dev_token(body: DevTokenRequest) -> dict[str, str]:
            """Local development only: never registered unless APP_ENV=dev."""
            import time

            import jwt

            claims: dict[str, Any] = {"sub": "dev-user", "exp": int(time.time()) + 3600}
            if body.tenant_id:
                claims["tenant_id"] = str(body.tenant_id)
            secret = settings.jwt_secret.get_secret_value()
            if len(secret) < 32:
                raise HTTPException(503, "JWT_SECRET is not configured")
            return {"token": jwt.encode(claims, secret, algorithm="HS256")}

    @app.post("/v1/ask")
    async def ask(
        body: AskRequest, request: Request, who: Annotated[Principal, Depends(principal)]
    ) -> EventSourceResponse:
        engine = request.app.state.services.engine
        as_of = body.as_of or date.today()

        async def stream() -> AsyncIterator[dict[str, str]]:
            async for event in engine.answer(
                body.question, who.tenant_id, as_of, uuid.uuid4(), actor=who.subject
            ):
                yield {"event": event["type"], "data": json.dumps(event, default=str)}

        return EventSourceResponse(stream())

    return app


def run() -> None:
    settings = Settings()
    uvicorn.run(create_app(settings), host=settings.api_host, port=settings.api_port)


if __name__ == "__main__":
    run()
