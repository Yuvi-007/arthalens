"""Guardrail and math-sandbox eval on the golden set, against the real database.

uv run python evals/run_engine_eval.py
"""

import asyncio
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

import asyncpg  # noqa: E402
from retailedge_api.config import Settings  # noqa: E402
from retailedge_api.engine.facts import PostgresFacts  # noqa: E402
from retailedge_api.engine.guardrail import check_question  # noqa: E402
from retailedge_api.engine.sandbox import FactRef, Sandbox  # noqa: E402

AS_OF = date(2026, 12, 1)


async def main() -> None:
    golden = json.loads((ROOT / "evals" / "golden.json").read_text(encoding="utf-8"))
    guard = [
        {
            "id": g["id"],
            "expected": g["blocked"],
            "got": check_question(g["q"]).blocked,
            "known_gap": g.get("known_gap"),
        }
        for g in golden["guardrail"]
    ]
    gated = [g for g in guard if not g["known_gap"]]
    s = Settings()
    conn = await asyncpg.connect(
        host=s.postgres_host,
        port=s.postgres_port,
        user="retailedge_app",
        password=s.retailedge_app_password.get_secret_value(),
        database=s.postgres_db,
    )
    sandbox, maths = Sandbox(PostgresFacts(conn)), []
    for m in golden["math"]:
        metrics = m.get("metrics") or [m["metric"]]
        refs = [FactRef(m["isin"], x, m["basis"], m["period"]).__dict__ for x in metrics]
        result = await sandbox.run({"op": m["op"], "refs": refs}, AS_OF)
        maths.append(
            {
                "id": m["id"],
                "expected": m["expected"],
                "got": result.display,
                "formula": result.formula,
                "inputs": [f"{f.doc_id[:16]}:{f.page}" for f in result.inputs],
            }
        )
    await conn.close()
    report = {
        "guardrail_accuracy": sum(g["expected"] == g["got"] for g in gated) / len(gated),
        "known_gaps": {g["id"]: g for g in guard if g["known_gap"]},
        "math_exact": sum(m["expected"] == m["got"] for m in maths) / len(maths),
        "guardrail": guard,
        "math": maths,
    }
    (ROOT / "evals" / "results" / "engine.json").write_text(json.dumps(report, indent=1) + "\n")
    print(f"guardrail accuracy {report['guardrail_accuracy']:.3f} ({len(gated)} gated questions)")
    for gid, g in report["known_gaps"].items():
        print(f"  known gap {gid}: {g['known_gap']} -> {'blocked' if g['got'] else 'NOT blocked'}")
    print(f"math exact match   {report['math_exact']:.3f} ({len(maths)} operations)")
    for m in maths:
        print(
            f"  {m['id']}: {m['got']} (expected {m['expected']})  {m['formula']}"
            f"  cites {m['inputs']}"
        )


if __name__ == "__main__":
    asyncio.run(main())
