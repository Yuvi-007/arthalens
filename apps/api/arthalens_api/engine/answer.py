"""Cited answers, fail-closed (README Sec 4). Order of checks:
question guardrail -> tenant-scoped retrieval -> LLM picks sandbox operations (never does
maths) -> LLM writes sentences citing passages (C#) or sandbox results (M#) -> every sentence
must cite known sources and every number in it must appear in those sources -> answer
guardrail. If nothing survives, the reply is NOT_DISCLOSED. Every step is audited."""

import asyncio
import inspect
import json
import re
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import asdict
from datetime import date
from typing import Any, Protocol

from arthalens_api.engine.guardrail import REFUSAL, check_answer, check_question
from arthalens_api.engine.sandbox import FactRef, MathError, MathResult, NotDisclosed

NOT_DISCLOSED = "Not disclosed in indexed filings."
MAX_MATH = 3
_NUMBER = re.compile(r"(?<![A-Za-z\d.])\d[\d,]*(?:\.\d+)?(?![A-Za-z\d])")

SYSTEM = (
    "You are ArthaLens, a research assistant for Indian listed-company filings. Use only the "
    "numbered sources given. Never give investment advice, ratings or price targets. Never do "
    "arithmetic yourself: any computed figure must come from an M# sandbox result, copied exactly."
)


class LLM(Protocol):
    async def generate_json(
        self, system: str, prompt: str, schema: dict[str, Any]
    ) -> dict[str, Any]: ...


Catalog = Callable[[set[str], date], Awaitable[list[FactRef]]]
Audit = Callable[[dict[str, Any]], Any]

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "math": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "op": {
                        "type": "string",
                        "enum": ["yoy", "qoq", "change", "difference", "ratio", "cagr"],
                    },
                    "refs": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                k: {"type": "string"}
                                for k in ("isin", "metric", "basis", "fiscal_period")
                            },
                            "required": ["isin", "metric", "basis", "fiscal_period"],
                        },
                    },
                    "years": {"type": "integer"},
                },
                "required": ["op", "refs"],
            },
        }
    },
    "required": ["math"],
}
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "sentences": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "sources": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["text", "sources"],
            },
        }
    },
    "required": ["sentences"],
}


def numbers_in(text: str) -> set[str]:
    return {m.group(0).rstrip(",").replace(",", "") for m in _NUMBER.finditer(text)}


def chunk_citation(hit: dict[str, Any]) -> str:
    return f"[{hit['doc_id'][:16]}:{hit['page']}:{','.join(hit['bbox'])}]"


def math_citations(result: MathResult) -> list[str]:
    return [f"[{f.doc_id[:16]}:{f.page}:{','.join(f.bbox)}]" for f in result.inputs]


class AnswerEngine:
    def __init__(
        self, retriever: Any, sandbox: Any, llm: LLM, catalog: Catalog, audit: Audit
    ) -> None:
        self.retriever, self.sandbox, self.llm, self.catalog, self._audit = (
            retriever,
            sandbox,
            llm,
            catalog,
            audit,
        )

    async def _log(
        self,
        event_type: str,
        request_id: uuid.UUID,
        tenant: uuid.UUID | None,
        actor: str,
        payload: dict[str, Any],
    ) -> None:
        result = self._audit(
            {
                "event_type": event_type,
                "request_id": request_id,
                "tenant_id": tenant,
                "actor": actor,
                "payload": payload,
            }
        )
        if inspect.isawaitable(result):
            await result

    async def answer(
        self,
        question: str,
        tenant: uuid.UUID | None,
        as_of: date,
        request_id: uuid.UUID,
        actor: str = "api",
    ) -> AsyncIterator[dict[str, Any]]:
        async def log(kind: str, payload: dict[str, Any]) -> None:
            await self._log(kind, request_id, tenant, actor, payload)

        await log("query", {"question": question, "as_of": as_of.isoformat()})
        verdict = check_question(question)
        if verdict.blocked:
            await log("guardrail", {"stage": "question", "reason": verdict.reason})
            yield {
                "type": "done",
                "status": "refused",
                "text": REFUSAL,
                "request_id": str(request_id),
            }
            return

        yield {"type": "status", "stage": "retrieving"}
        result = await asyncio.to_thread(self.retriever.search, question, tenant, 8)
        hits = result.hits
        await log(
            "retrieval",
            {
                "chunks": [chunk_citation(h) for h in hits],
                "reranked": result.reranked,
                "expanded_query": result.expanded_query,
            },
        )
        passages = {f"C{i}": h for i, h in enumerate(hits, 1)}
        maths: dict[str, MathResult] = {}
        sentences: list[dict[str, Any]] = []
        try:
            refs = await self.catalog({h["isin"] for h in hits if h.get("isin")}, as_of)
            plan = await self.llm.generate_json(
                SYSTEM, self._plan_prompt(question, passages, refs), PLAN_SCHEMA
            )
            requests = list(plan.get("math", []))[:MAX_MATH]
            if requests:
                yield {"type": "status", "stage": "calculating"}
                outcomes = []
                for request in requests:
                    try:
                        maths[f"M{len(maths) + 1}"] = await self.sandbox.run(request, as_of)
                        outcomes.append(
                            {"op": request.get("op"), "refs": request.get("refs"), "ok": True}
                        )
                    except (MathError, NotDisclosed) as error:
                        outcomes.append(
                            {
                                "op": request.get("op"),
                                "refs": request.get("refs"),
                                "error": str(error),
                            }
                        )
                await log("sql_execution", {"operations": outcomes})
            yield {"type": "status", "stage": "writing"}
            draft = await self.llm.generate_json(
                SYSTEM, self._answer_prompt(question, passages, maths), ANSWER_SCHEMA
            )
            sentences = list(draft.get("sentences", []))
        except Exception as error:  # fail closed on any model or planning failure
            await log("response", {"status": "not_disclosed", "error": type(error).__name__})
            yield {
                "type": "done",
                "status": "not_disclosed",
                "text": NOT_DISCLOSED,
                "dropped": 0,
                "request_id": str(request_id),
            }
            return

        kept, dropped = self._validate(sentences, passages, maths)
        blocked = next((v for s in kept if (v := check_answer(s["text"])).blocked), None)
        if blocked:
            await log("guardrail", {"stage": "answer", "reason": blocked.reason})
            await log("response", {"status": "refused"})
            yield {
                "type": "done",
                "status": "refused",
                "text": REFUSAL,
                "dropped": dropped,
                "request_id": str(request_id),
            }
            return
        status = "answered" if kept else "not_disclosed"
        await log("response", {"status": status, "sentences": kept, "dropped": dropped})
        for sentence in kept:
            yield {"type": "sentence", **sentence}
        done: dict[str, Any] = {
            "type": "done",
            "status": status,
            "dropped": dropped,
            "request_id": str(request_id),
        }
        if not kept:
            done["text"] = NOT_DISCLOSED
        yield done

    @staticmethod
    def _plan_prompt(
        question: str, passages: dict[str, dict[str, Any]], refs: list[FactRef]
    ) -> str:
        listing = "\n".join(f"{k}: {h['text'][:600]}" for k, h in passages.items())
        facts = json.dumps([asdict(r) for r in refs])
        return (
            f"QUESTION: {question}\n\nSOURCES:\n{listing}\n\nFACTS available to the sandbox "
            f"(values hidden): {facts}\n\nIf the question needs growth, change, difference, ratio "
            f"or CAGR, list up to {MAX_MATH} sandbox operations using only these facts. "
            "Otherwise return an empty list."
        )

    @staticmethod
    def _answer_prompt(
        question: str, passages: dict[str, dict[str, Any]], maths: dict[str, MathResult]
    ) -> str:
        listing = "\n".join(f"{k}: {h['text'][:1200]}" for k, h in passages.items())
        computed = (
            "\n".join(f"{k}: {m.op} = {m.display} {m.unit} ({m.formula})" for k, m in maths.items())
            or "none"
        )
        return (
            f"QUESTION: {question}\n\nSOURCES:\n{listing}\n\nSANDBOX RESULTS:\n{computed}\n\n"
            "Answer in short factual sentences. Each sentence lists the ids it relies on in "
            "'sources'. Copy numbers exactly as they appear in those sources. If the sources "
            "do not answer the question, return no sentences."
        )

    @staticmethod
    def _validate(
        sentences: list[dict[str, Any]],
        passages: dict[str, dict[str, Any]],
        maths: dict[str, MathResult],
    ) -> tuple[list[dict[str, Any]], int]:
        kept, dropped = [], 0
        for sentence in sentences:
            text, sources = str(sentence.get("text", "")).strip(), list(sentence.get("sources", []))
            if (
                not text
                or not sources
                or any(s not in passages and s not in maths for s in sources)
            ):
                dropped += 1
                continue
            allowed: set[str] = set()
            citations: list[str] = []
            for source in sources:
                if source in passages:
                    allowed |= numbers_in(passages[source]["text"])
                    citations.append(chunk_citation(passages[source]))
                else:
                    shown = maths[source].display
                    allowed |= {shown, shown.lstrip("-")}
                    citations.extend(math_citations(maths[source]))
            if not numbers_in(text) <= allowed:
                dropped += 1
                continue
            kept.append({"text": text, "citations": list(dict.fromkeys(citations))})
        return kept, dropped
