"""DeepEval metrics over the latest live answers (evals/results/answers.json).

    uv run --directory evals python run_deepeval.py

JUDGE: Gemini (same model family that wrote the answers). Same-family judging tends to be
lenient, so read these scores as an upper bound. Telemetry to DeepEval/Confident AI is disabled.
"""

import os

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")  # must be set before importing deepeval
os.environ.setdefault("DEEPEVAL_DISABLE_PROGRESS_BAR", "YES")

import json  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

from deepeval.metrics import AnswerRelevancyMetric, FaithfulnessMetric  # noqa: E402
from deepeval.models import GeminiModel  # noqa: E402
from deepeval.test_case import LLMTestCase  # noqa: E402
from pydantic import SecretStr  # noqa: E402
from pydantic_settings import BaseSettings, SettingsConfigDict  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAUSE = float(os.environ.get("EVAL_PAUSE_SECONDS", "4"))


class Keys(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"


def main() -> None:
    keys = Keys()
    judge = GeminiModel(
        model=keys.gemini_model, api_key=keys.gemini_api_key.get_secret_value(), temperature=0
    )
    answers = json.loads((ROOT / "evals" / "results" / "answers.json").read_text(encoding="utf-8"))
    rows = [
        r
        for r in answers["rows"]
        if r["status"] == "answered"
        and r["kind"] in ("retrieval", "math", "comparison")
        and r["context"]
    ]
    out = []
    for n, r in enumerate(rows, 1):
        case = LLMTestCase(
            input=r["q"],
            actual_output=" ".join(s["text"] for s in r["sentences"]),
            retrieval_context=[t for t in r["context"].values() if t],
        )
        scores = {}
        for metric in (
            FaithfulnessMetric(threshold=0.8, model=judge, async_mode=False, include_reason=False),
            AnswerRelevancyMetric(
                threshold=0.7, model=judge, async_mode=False, include_reason=False
            ),
        ):
            for attempt in range(3):
                try:
                    metric.measure(case)
                    scores[metric.__class__.__name__] = metric.score
                    break
                except Exception as error:  # noqa: BLE001 - rate limits: back off, then record as unscored
                    scores[metric.__class__.__name__] = None
                    print(
                        f"  {r['id']} {metric.__class__.__name__} attempt {attempt + 1}: {type(error).__name__}"
                    )
                    time.sleep(20 * (attempt + 1))
            time.sleep(PAUSE)
        out.append({"id": r["id"], **scores})
        print(f"[{n}/{len(rows)}] {r['id']} {scores}", flush=True)

    def mean(key: str) -> float | None:
        vals = [o[key] for o in out if o.get(key) is not None]
        return round(sum(vals) / len(vals), 3) if vals else None

    report = {
        "judge": f"{keys.gemini_model} (same family as the answer model; upper bound)",
        "cases": len(out),
        "faithfulness_mean": mean("FaithfulnessMetric"),
        "answer_relevancy_mean": mean("AnswerRelevancyMetric"),
        "faithfulness_pass_rate_0.8": round(
            sum((o.get("FaithfulnessMetric") or 0) >= 0.8 for o in out) / len(out), 3
        )
        if out
        else None,
        "unscored": sum(
            o.get(k) is None for o in out for k in ("FaithfulnessMetric", "AnswerRelevancyMetric")
        ),
        "rows": out,
    }
    (ROOT / "evals" / "results" / "deepeval.json").write_text(
        json.dumps(report, indent=1) + "\n", encoding="utf-8"
    )
    print({k: v for k, v in report.items() if k != "rows"})


if __name__ == "__main__":
    main()
