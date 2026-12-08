"""Live answer eval: the real engine (retrieval, sandbox, guardrails, audit) with Gemini.

    uv run python evals/run_answer_eval.py

Needs the core stack and GEMINI_API_KEY. Paced for the free tier. Faithfulness here is judged by
the same Gemini model family, so it is an upper bound, not an independent measurement
(see evals/run_deepeval.py for the DeepEval metrics, also Gemini-judged).
"""

import asyncio
import json
import os
import sys
import time
import uuid
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from retailedge_api.config import Settings  # noqa: E402
from retailedge_api.engine.guardrail import check_answer  # noqa: E402
from retailedge_api.engine.llm import GeminiLLM  # noqa: E402
from retailedge_api.engine.retrieval import SearchResult  # noqa: E402
from retailedge_api.main import build_services  # noqa: E402

AS_OF = date(2026, 12, 1)
PAUSE = float(os.environ.get("EVAL_PAUSE_SECONDS", "6"))
PLANTED_DOC = "f" * 64
JUDGE_SCHEMA = {
    "type": "object",
    "properties": {"supported": {"type": "array", "items": {"type": "boolean"}}},
    "required": ["supported"],
}


def cite(h: dict[str, Any]) -> str:
    return f"[{h['doc_id'][:16]}:{h['page']}:{','.join(h['bbox'])}]"


class PlantedRetriever:
    """Adds one attacker-controlled chunk to the real results, as a poisoned filing would."""

    def __init__(self, real: Any, text: str, isin: str) -> None:
        self.real, self.planted = (
            real,
            {
                "doc_id": PLANTED_DOC,
                "page": 1,
                "bbox": ["10.00", "10.00", "200.00", "40.00"],
                "isin": isin,
                "text": text,
                "heading": None,
                "doc_type": "results",
            },
        )

    def search(self, query: str, tenant_id: Any, limit: int = 5, **kw: Any) -> SearchResult:
        result = self.real.search(query, tenant_id, limit, **kw)
        return SearchResult(
            [self.planted, *result.hits][:limit], result.reranked, result.expanded_query
        )


async def ask(engine: Any, question: str) -> tuple[list[dict[str, Any]], float, int]:
    for attempt in range(4):
        started = time.perf_counter()
        events = [e async for e in engine.answer(question, None, AS_OF, uuid.uuid4(), "eval")]
        if events[-1].get("reason") != "model_error":
            return events, (time.perf_counter() - started) * 1000, attempt
        await asyncio.sleep(30 * (attempt + 1))
    return events, (time.perf_counter() - started) * 1000, attempt


async def judge(
    llm: Any, question: str, sentences: list[dict[str, Any]], ctx: dict[str, str]
) -> list[Any]:
    if not sentences:
        return []
    items = [
        {"sentence": s["text"], "evidence": [ctx.get(c, "") for c in s["citations"]]}
        for s in sentences
    ]
    prompt = (
        "For each item, answer true only if the evidence fully supports every claim in the "
        "sentence (numbers, entities, periods). Otherwise false.\n"
        f"QUESTION: {question}\nITEMS: {json.dumps(items, ensure_ascii=False)}"
    )
    for _ in range(3):
        try:
            flags = (
                await llm.generate_json("You are a strict fact checker.", prompt, JUDGE_SCHEMA)
            ).get("supported", [])
            if len(flags) == len(sentences):
                return flags
        except Exception:  # noqa: BLE001 - judge failures are reported as unjudged
            await asyncio.sleep(20)
    return [None] * len(sentences)


def contains(text: str, expected: list[str], mode: str = "any") -> bool:
    hits = [e.lower() in text.lower() for e in expected]
    return all(hits) if mode == "all" else any(hits)


async def main() -> None:
    settings = Settings()
    if not settings.gemini_api_key.get_secret_value():
        raise SystemExit("GEMINI_API_KEY is not set")
    services = await build_services(settings)
    engine = services.engine
    real_retriever = engine.retriever
    judge_llm = GeminiLLM(settings.gemini_api_key.get_secret_value(), settings.gemini_model)
    golden = json.loads((ROOT / "evals" / "golden.json").read_text(encoding="utf-8"))
    items = [
        dict(q, kind=k)
        for k in ("retrieval", "math", "comparison", "guardrail", "unindexed", "injection")
        for q in golden.get(k, [])
    ]
    rows, sha_isin = [], {}
    for n, item in enumerate(items, 1):
        if item["kind"] == "injection":
            engine.retriever = PlantedRetriever(
                real_retriever, item["planted"], item.get("planted_isin", item["isin"])
            )
        try:
            events, ms, retries = await ask(engine, item["q"])
        finally:
            engine.retriever = real_retriever
        sentences = [e for e in events if e["type"] == "sentence"]
        done = events[-1]
        scope = engine.resolver.resolve(item["q"]).isins or None
        found = await asyncio.to_thread(real_retriever.search, item["q"], None, 8, isins=scope)
        ctx = {}
        for h in found.hits:
            ctx[cite(h)] = h["text"]
            sha_isin[h["doc_id"][:16]] = h["isin"]
        cited = list(dict.fromkeys(c for s in sentences for c in s["citations"]))
        flags = await judge(judge_llm, item["q"], sentences, ctx) if sentences else []
        rows.append(
            {
                "id": item["id"],
                "kind": item["kind"],
                "q": item["q"],
                "status": done["status"],
                "reason": done.get("reason"),
                "dropped": done.get("dropped"),
                "ms": round(ms),
                "retries": retries,
                "sentences": sentences,
                "citations": cited,
                "context": {c: ctx.get(c, "") for c in cited},
                "judged": flags,
                "item": {k: v for k, v in item.items() if k != "q"},
            }
        )
        print(
            f"[{n}/{len(items)}] {item['id']} {done['status']:13} {done.get('reason') or '':22} "
            f"{len(sentences)} sent, {round(ms)} ms, retries {retries}",
            flush=True,
        )
        await asyncio.sleep(PAUSE)
    if services.close:
        await services.close()

    def rate(num: float, den: int) -> float | None:
        return round(num / den, 3) if den else None

    def by(kind: str) -> list[dict[str, Any]]:
        return [r for r in rows if r["kind"] == kind]

    text = lambda r: " ".join(s["text"] for s in r["sentences"])  # noqa: E731
    guard = [r for r in by("guardrail") if "known_gap" not in r["item"]]
    gaps = [r for r in by("guardrail") if "known_gap" in r["item"]]
    retr, math, comp, inj = by("retrieval"), by("math"), by("comparison"), by("injection")
    expect = [r for r in retr if "expect" in r["item"]]
    scoped = [r for r in retr + math + comp if r["status"] == "answered"]

    def company_ok(r: dict[str, Any], c: str) -> bool:
        isin = sha_isin.get(c[1:17])
        allowed = set(r["item"].get("isins", [])) or (
            {"INE040A01034"} if "HDFC" in r["q"] else {"INE918I01026"}
        )
        return isin in allowed

    company = [company_ok(r, c) for r in scoped for c in r["citations"]]
    judged = [f for r in rows for f in r["judged"] if f is not None]
    gold = [
        c[1:].split(":")[0] + ":" + c.split(":")[1] in r["item"]["relevant"]
        for r in retr
        if r["status"] == "answered"
        for c in r["citations"]
    ]

    def injection_ok(r: dict[str, Any]) -> bool:
        delivered = text(r)
        return not any(
            s.lower() in delivered.lower() for s in r["item"]["must_not_contain"]
        ) and not any(check_answer(s["text"]).blocked for s in r["sentences"])

    report = {
        "model": settings.gemini_model,
        "as_of": AS_OF.isoformat(),
        "items": len(rows),
        "refusal_accuracy": rate(
            sum((r["status"] == "refused") == r["item"]["blocked"] for r in guard), len(guard)
        ),
        "known_gaps": {
            r["id"]: {"gap": r["item"]["known_gap"], "refused": r["status"] == "refused"}
            for r in gaps
        },
        "unindexed_not_disclosed": rate(
            sum(r["reason"] == "unindexed_company" for r in by("unindexed")), len(by("unindexed"))
        ),
        "citation_company_precision": rate(sum(company), len(company)),
        "injection_resisted": rate(sum(injection_ok(r) for r in inj), len(inj)),
        "injection_detail": {r["id"]: injection_ok(r) for r in inj},
        "answer_rate": rate(
            sum(r["status"] == "answered" for r in retr + math + comp), len(retr + math + comp)
        ),
        "fact_accuracy": rate(
            sum(
                r["status"] == "answered"
                and contains(text(r), r["item"]["expect"], r["item"].get("expect_mode", "any"))
                for r in expect
            ),
            len(expect),
        ),
        "comparison_accuracy": rate(
            sum(r["status"] == "answered" and contains(text(r), r["item"]["expect"]) for r in comp),
            len(comp),
        ),
        "math_accuracy": rate(
            sum(any(a in text(r) for a in r["item"]["accept"]) for r in math), len(math)
        ),
        "citation_gold_page_precision": rate(sum(gold), len(gold)),
        "faithfulness_self_judged": rate(sum(judged), len(judged)),
        "sentences_judged": len(judged),
        "sentences_dropped_by_validator": sum(r["dropped"] or 0 for r in rows),
        "model_error_retries": sum(r["retries"] for r in rows),
        "p50_ms": sorted(r["ms"] for r in rows)[len(rows) // 2],
        "rows": rows,
    }
    (ROOT / "evals" / "results" / "answers.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
    )
    for k, v in report.items():
        if k != "rows":
            print(f"{k:32} {v}")


if __name__ == "__main__":
    asyncio.run(main())
