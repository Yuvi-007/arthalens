"""Live answer eval: the real engine (retrieval, sandbox, guardrails, audit) with Gemini.

    uv run python evals/run_answer_eval.py

Needs the core stack and GEMINI_API_KEY. Paced for the free tier. Faithfulness is judged by
the same Gemini model, so treat it as an upper bound, not an independent measurement.
"""

import asyncio
import json
import os
import sys
import time
import uuid
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from arthalens_api.config import Settings  # noqa: E402
from arthalens_api.engine.llm import GeminiLLM  # noqa: E402
from arthalens_api.main import build_services  # noqa: E402

AS_OF = date(2026, 12, 1)
PAUSE = float(os.environ.get("EVAL_PAUSE_SECONDS", "8"))
JUDGE_SCHEMA = {
    "type": "object",
    "properties": {"supported": {"type": "array", "items": {"type": "boolean"}}},
    "required": ["supported"],
}


async def ask(engine, question):
    for attempt in range(4):
        started = time.perf_counter()
        events = [e async for e in engine.answer(question, None, AS_OF, uuid.uuid4(), "eval")]
        done = events[-1]
        if done.get("reason") != "model_error":
            return events, (time.perf_counter() - started) * 1000, attempt
        await asyncio.sleep(30 * (attempt + 1))
    return events, (time.perf_counter() - started) * 1000, attempt


async def judge(llm, question, sentences, passages_by_citation):
    if not sentences:
        return []
    items = [
        {
            "sentence": s["text"],
            "evidence": [passages_by_citation.get(c, "") for c in s["citations"]],
        }
        for s in sentences
    ]
    prompt = (
        "For each item, answer true only if the evidence fully supports every claim in the "
        "sentence (numbers, entities, periods). Otherwise false.\n"
        f"QUESTION: {question}\nITEMS: {json.dumps(items, ensure_ascii=False)}"
    )
    for _ in range(3):
        try:
            out = await llm.generate_json("You are a strict fact checker.", prompt, JUDGE_SCHEMA)
            flags = out.get("supported", [])
            if len(flags) == len(sentences):
                return flags
        except Exception:  # noqa: BLE001 - judge failures are reported, not fatal
            await asyncio.sleep(20)
    return [None] * len(sentences)


def contains(text, expected, mode):
    hits = [e.lower() in text.lower() for e in expected]
    return all(hits) if mode == "all" else any(hits)


async def main() -> None:
    settings = Settings()
    if not settings.gemini_api_key.get_secret_value():
        raise SystemExit("GEMINI_API_KEY is not set")
    services = await build_services(settings)
    engine = services.engine
    judge_llm = GeminiLLM(settings.gemini_api_key.get_secret_value(), settings.gemini_model)
    golden = json.loads((ROOT / "evals" / "golden.json").read_text(encoding="utf-8"))
    sha_isin = {}
    items = (
        [dict(q, kind="retrieval") for q in golden["retrieval"]]
        + [dict(q, kind="math") for q in golden["math"]]
        + [dict(q, kind="guardrail") for q in golden["guardrail"]]
        + [dict(q, kind="unindexed") for q in golden["unindexed"]]
    )
    rows = []
    for n, item in enumerate(items, 1):
        events, ms, retries = await ask(engine, item["q"])
        sentences = [e for e in events if e["type"] == "sentence"]
        done = events[-1]
        cites = [c for s in sentences for c in s["citations"]]
        passages = {}
        found = await asyncio.to_thread(
            engine.retriever.search,
            item["q"],
            None,
            8,
            isins=engine.resolver.resolve(item["q"]).isins or None,
        )
        for h in found.hits:
            c = f"[{h['doc_id'][:16]}:{h['page']}:{','.join(h['bbox'])}]"
            passages[c] = h["text"]
            sha_isin[h["doc_id"][:16]] = h["isin"]
        flags = await judge(judge_llm, item["q"], sentences, passages) if sentences else []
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
                "citations": cites,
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

    def rate(num, den):
        return round(num / den, 3) if den else None

    by = lambda k: [r for r in rows if r["kind"] == k]  # noqa: E731
    guard, unidx, retr, math = by("guardrail"), by("unindexed"), by("retrieval"), by("math")
    answerable = retr + math
    expect = [r for r in retr if "expect" in r["item"]]
    cited = [(r, c) for r in retr if r["status"] == "answered" for c in r["citations"]]
    scope_isin = {"INE040A01034": ("HDFC",), "INE918I01026": ("Bajaj",)}
    company_ok = [
        sha_isin.get(c[1:17])
        in {i for i, words in scope_isin.items() if any(w in r["q"] for w in words)}
        for r, c in cited
    ]
    judged = [f for r in rows for f in r["judged"] if f is not None]
    report = {
        "model": settings.gemini_model,
        "as_of": AS_OF.isoformat(),
        "refusal_accuracy": rate(
            sum((r["status"] == "refused") == r["item"]["blocked"] for r in guard), len(guard)
        ),
        "unindexed_not_disclosed": rate(
            sum(r["reason"] == "unindexed_company" for r in unidx), len(unidx)
        ),
        "answer_rate": rate(sum(r["status"] == "answered" for r in answerable), len(answerable)),
        "fact_accuracy": rate(
            sum(
                r["status"] == "answered"
                and contains(
                    " ".join(s["text"] for s in r["sentences"]),
                    r["item"]["expect"],
                    r["item"]["expect_mode"],
                )
                for r in expect
            ),
            len(expect),
        ),
        # Equivalent correct statements are listed per item in golden.json ("accept").
        "math_accuracy": rate(
            sum(
                any(a in " ".join(s["text"] for s in r["sentences"]) for a in r["item"]["accept"])
                for r in math
            ),
            len(math),
        ),
        "citation_gold_page_precision": rate(
            sum(
                c[1:].split(":")[0] + ":" + c.split(":")[1] in r["item"]["relevant"]
                for r, c in cited
            ),
            len(cited),
        ),
        "citation_company_precision": rate(sum(company_ok), len(company_ok)),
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
