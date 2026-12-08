"""Research Matrix: rows are companies, columns are questions or reported figures.

Question cells run the full answer engine with the company scope forced to the row, so a cell
can only cite its own company. Figure cells never touch the LLM: they come from point-in-time
facts or the deterministic sandbox. Cells run with bounded concurrency (the Gemini free tier
rejects bursts), model errors are retried with backoff, and one failed cell never stops the rest.
"""

import asyncio
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from typing import Any, Literal

from retailedge_api.engine.answer import math_citations
from retailedge_api.engine.sandbox import Fact, FactRef, MathError, MathResult, NotDisclosed

MAX_ROWS, MAX_COLUMNS = 10, 8
OPS = {"value", "yoy", "qoq", "change"}


class MatrixError(ValueError):
    pass


@dataclass(frozen=True)
class Row:
    isin: str
    name: str


@dataclass(frozen=True)
class Column:
    id: str
    label: str
    kind: Literal["question", "metric"]
    prompt: str | None = None
    metric: str | None = None
    basis: str | None = None
    fiscal_period: str | None = None
    op: str | None = None


def validate_matrix(rows: list[Row], columns: list[Column]) -> None:
    if not rows or len(rows) > MAX_ROWS:
        raise MatrixError(f"choose 1-{MAX_ROWS} companies")
    if not columns or len(columns) > MAX_COLUMNS:
        raise MatrixError(f"choose 1-{MAX_COLUMNS} columns")
    if len({c.id for c in columns}) != len(columns):
        raise MatrixError("column ids must be unique")
    for c in columns:
        if c.kind == "question" and not (c.prompt and c.prompt.strip()):
            raise MatrixError(f"column {c.id} needs a question")
        if c.kind == "metric" and (
            c.op not in OPS or not (c.metric and c.basis and c.fiscal_period)
        ):
            raise MatrixError(f"column {c.id} needs metric, basis, period and a supported op")


def _fact_citation(f: Fact) -> str:
    return f"[{f.doc_id[:16]}:{f.page}:{','.join(f.bbox)}]"


def _fact_input(f: Fact) -> dict[str, Any]:
    return {
        "metric": f.ref.metric,
        "fiscal_period": f.ref.fiscal_period,
        "basis": f.ref.basis,
        "value": str(f.value),
        "unit": f.unit,
        "citation": _fact_citation(f),
    }


class MatrixRunner:
    def __init__(
        self,
        engine: Any,
        sandbox: Any,
        facts: Any,
        concurrency: int = 2,
        max_attempts: int = 3,
        backoff_seconds: float = 8.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.engine, self.sandbox, self.facts = engine, sandbox, facts
        self.concurrency, self.max_attempts = concurrency, max_attempts
        self.backoff, self.sleep = backoff_seconds, sleep

    async def run(
        self,
        rows: list[Row],
        columns: list[Column],
        tenant: uuid.UUID | None,
        as_of: date,
        matrix_id: uuid.UUID,
        actor: str,
    ) -> AsyncIterator[dict[str, Any]]:
        validate_matrix(rows, columns)
        gate = asyncio.Semaphore(self.concurrency)
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

        async def worker(row: Row, column: Column) -> None:
            async with gate:
                try:
                    if column.kind == "metric":
                        cell = await self._metric(row, column, as_of)
                    else:
                        cell = await self._question(row, column, tenant, as_of, actor)
                except Exception as error:  # isolate: report this cell, keep the others going
                    cell = {"status": "error", "reason": type(error).__name__}
            await queue.put({"type": "cell", "row": row.isin, "col": column.id, **cell})

        tasks = [asyncio.create_task(worker(r, c)) for r in rows for c in columns]
        try:
            for _ in tasks:
                yield await queue.get()
        finally:
            for task in tasks:
                task.cancel()
        yield {"type": "done", "matrix_id": str(matrix_id), "cells": len(tasks)}

    async def _question(
        self, row: Row, column: Column, tenant: uuid.UUID | None, as_of: date, actor: str
    ) -> dict[str, Any]:
        question = f"{row.name}: {column.prompt}"
        for attempt in range(1, self.max_attempts + 1):
            sentences: list[dict[str, Any]] = []
            done: dict[str, Any] = {}
            async for event in self.engine.answer(
                question, tenant, as_of, uuid.uuid4(), actor, scope_isins={row.isin}
            ):
                if event["type"] == "sentence":
                    sentences.append(
                        {k: event[k] for k in ("text", "citations", "computed") if k in event}
                    )
                elif event["type"] == "done":
                    done = event
            if done.get("reason") != "model_error" or attempt == self.max_attempts:
                break
            await self.sleep(self.backoff * attempt)
        citations = list(dict.fromkeys(c for s in sentences for c in s["citations"]))
        return {
            "kind": "question",
            "status": done.get("status", "error"),
            "reason": done.get("reason"),
            "sentences": sentences,
            "citations": citations,
            "attempts": attempt,
            "request_id": done.get("request_id"),
        }

    async def _metric(self, row: Row, column: Column, as_of: date) -> dict[str, Any]:
        assert column.metric and column.basis and column.fiscal_period  # noqa: S101  # nosec B101
        ref = FactRef(row.isin, column.metric, column.basis, column.fiscal_period)
        if column.op == "value":
            found = await self.facts.get(ref, as_of)
            if found is None:
                return {"kind": "metric", "status": "not_disclosed", "citations": []}
            return {
                "kind": "metric",
                "status": "answered",
                "op": "value",
                "value": str(found.value),
                "display": str(found.value),
                "unit": found.unit,
                "citations": [_fact_citation(found)],
                "inputs": [_fact_input(found)],
            }
        try:
            result: MathResult = await self.sandbox.run(
                {"op": column.op, "refs": [ref.__dict__]}, as_of
            )
        except NotDisclosed:
            return {"kind": "metric", "status": "not_disclosed", "citations": []}
        except MathError as error:
            return {"kind": "metric", "status": "error", "reason": str(error), "citations": []}
        return {
            "kind": "metric",
            "status": "answered",
            "op": result.op,
            "value": str(result.value),
            "display": result.display,
            "unit": result.unit,
            "formula": result.formula,
            "citations": math_citations(result),
            "inputs": [_fact_input(f) for f in result.inputs],
        }


Owner = tuple[uuid.UUID | None, str]  # (tenant_id, user subject)


class MatrixStore:
    """Finished matrices, kept briefly so /export rebuilds from server-side results only.
    Owner-scoped by (tenant_id, user) (finding L5): another user's or another tenant's
    matrix id returns nothing."""

    def __init__(
        self, ttl_seconds: float = 3600, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.ttl, self.clock = ttl_seconds, clock
        self._items: dict[uuid.UUID, tuple[Owner, float, dict[str, Any]]] = {}

    def put(self, matrix_id: uuid.UUID, owner: Owner, result: dict[str, Any]) -> None:
        now = self.clock()
        self._items = {k: v for k, v in self._items.items() if now - v[1] <= self.ttl}
        self._items[matrix_id] = (owner, now, result)

    def get(self, matrix_id: uuid.UUID, owner: Owner) -> dict[str, Any] | None:
        item = self._items.get(matrix_id)
        if item is None or item[0] != owner or self.clock() - item[1] > self.ttl:
            return None
        return item[2]
