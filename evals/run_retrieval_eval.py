"""Retrieval eval on the golden set: hit@1, hit@3 and MRR@5 for three configurations.

Run from the repo root with the core stack and the reranker service up:
    uv run python evals/run_retrieval_eval.py
"""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from retailedge_api.config import Settings  # noqa: E402
from retailedge_api.engine.retrieval import Retriever  # noqa: E402

MODES = {
    "hybrid": {"expand": False, "rerank": False},
    "hybrid+glossary": {"expand": True, "rerank": False},
    "hybrid+glossary+rerank": {"expand": True, "rerank": True},
}


def evaluate(retriever: Retriever, questions: list[dict], expand: bool, rerank: bool) -> dict:
    rows, hit1, hit3, rr, latencies = [], 0, 0, 0.0, []
    for q in questions:
        started = time.perf_counter()
        result = retriever.search(q["q"], tenant_id=None, limit=5, expand=expand, rerank=rerank)
        latencies.append((time.perf_counter() - started) * 1000)
        if rerank and not result.reranked:
            raise SystemExit("reranker is not reachable; start services/reranker first")
        got = [f"{h['doc_id'][:16]}:{h['page']}" for h in result.hits]
        rank = next((i + 1 for i, g in enumerate(got) if g in q["relevant"]), None)
        hit1 += rank == 1
        hit3 += rank is not None and rank <= 3
        rr += 1 / rank if rank else 0
        rows.append({"id": q["id"], "rank": rank, "top3": got[:3]})
    n = len(questions)
    latencies.sort()
    return {
        "hit@1": round(hit1 / n, 3),
        "hit@3": round(hit3 / n, 3),
        "mrr@5": round(rr / n, 3),
        "p50_ms": round(latencies[n // 2]),
        "max_ms": round(latencies[-1]),
        "rows": rows,
    }


def main() -> None:
    golden = json.loads((ROOT / "evals" / "golden.json").read_text(encoding="utf-8"))
    questions = golden["retrieval"]
    retriever = Retriever.from_settings(Settings())
    retriever.search("warm up", tenant_id=None)
    report = {name: evaluate(retriever, questions, **cfg) for name, cfg in MODES.items()}
    abbrev = [q for q in questions if q.get("abbreviation")]
    report["abbreviations_only"] = {
        name: {k: v for k, v in evaluate(retriever, abbrev, **cfg).items() if k != "rows"}
        for name, cfg in MODES.items()
    }
    out = ROOT / "evals" / "results" / "retrieval.json"
    out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    for name in MODES:
        r = report[name]
        print(
            f"{name:24} hit@1 {r['hit@1']:.3f}  hit@3 {r['hit@3']:.3f}  "
            f"mrr@5 {r['mrr@5']:.3f}  p50 {r['p50_ms']} ms"
        )
    for name, r in report["abbreviations_only"].items():
        print(f"  abbreviations {name:24} hit@1 {r['hit@1']:.3f}  hit@3 {r['hit@3']:.3f}")


if __name__ == "__main__":
    main()
