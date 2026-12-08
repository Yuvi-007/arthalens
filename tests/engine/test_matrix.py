import asyncio
import uuid
from datetime import date
from decimal import Decimal

import pytest
from retailedge_api.engine.matrix import Column, MatrixError, MatrixRunner, MatrixStore, Row
from retailedge_api.engine.sandbox import Fact, FactRef, MathResult, NotDisclosed

HDFC, BAJAJ = "INE040A01034", "INE918I01026"
ROWS = [Row(HDFC, "HDFC Bank"), Row(BAJAJ, "Bajaj Finserv")]
SHA = "1a25f460842bbd8e" + "0" * 48
ASOF = date(2026, 12, 1)


def q(cid, prompt="What is the gross NPA ratio?"):
    return Column(cid, prompt, "question", prompt=prompt)


def m(cid, metric="net_profit", op="value"):
    return Column(
        cid, metric, "metric", metric=metric, basis="standalone", fiscal_period="FY2027-Q2", op=op
    )


class FakeEngine:
    def __init__(self, fail_times=0, raise_for=None, delay=0.0):
        self.calls, self.active, self.peak = [], 0, 0
        self.fail_times, self.raise_for, self.delay = fail_times, raise_for, delay

    async def answer(self, question, tenant, as_of, request_id, actor="api", scope_isins=None):
        self.calls.append((question, scope_isins))
        self.active += 1
        self.peak = max(self.peak, self.active)
        await asyncio.sleep(self.delay)
        self.active -= 1
        if self.raise_for and self.raise_for in question:
            raise RuntimeError("boom")
        if self.fail_times:
            self.fail_times -= 1
            yield {"type": "done", "status": "not_disclosed", "reason": "model_error", "dropped": 0}
            return
        yield {
            "type": "sentence",
            "text": "Ratio was 1.11%.",
            "citations": [f"[{SHA[:16]}:2:1.00,2.00,3.00,4.00]"],
        }
        yield {"type": "done", "status": "answered", "dropped": 0}


def fact(ref, value="19509.96", unit="INR_CRORE"):
    return Fact(ref, Decimal(value), unit, SHA, 2, ("270.76", "360.96", "300.54", "365.84"))


class FakeFacts:
    async def get(self, ref, as_of):
        return fact(ref) if ref.isin == HDFC else None


class FakeSandbox:
    async def run(self, request, as_of):
        ref = FactRef(**request["refs"][0])
        if ref.isin != HDFC:
            raise NotDisclosed("missing")
        prior = FactRef(ref.isin, ref.metric, ref.basis, "FY2026-Q2")
        return MathResult(
            "yoy",
            Decimal("4.6599"),
            "percent",
            "(19509.96 / 18641.28 - 1) x 100",
            [fact(ref), fact(prior, "18641.28")],
        )


def runner(engine=None, concurrency=2, sleeps=None):
    async def sleep(seconds):
        if sleeps is not None:
            sleeps.append(seconds)

    return MatrixRunner(
        engine or FakeEngine(), FakeSandbox(), FakeFacts(), concurrency=concurrency, sleep=sleep
    )


async def collect(r, rows, cols):
    return [e async for e in r.run(rows, cols, None, ASOF, uuid.uuid4(), "analyst-1")]


async def test_each_row_forces_its_own_company_scope():
    eng = FakeEngine()
    await collect(runner(eng), ROWS, [q("c1")])
    assert sorted(tuple(s) for _, s in eng.calls) == sorted([(BAJAJ,), (HDFC,)])
    assert {question.split(":")[0] for question, _ in eng.calls} == {"HDFC Bank", "Bajaj Finserv"}


async def test_every_cell_reported_once_then_done():
    events = await collect(runner(), ROWS, [q("c1"), m("c2")])
    cells = [(e["row"], e["col"]) for e in events if e["type"] == "cell"]
    assert sorted(cells) == sorted((r.isin, c) for r in ROWS for c in ("c1", "c2"))
    assert events[-1]["type"] == "done" and events[-1]["cells"] == 4


async def test_concurrency_is_capped():
    eng = FakeEngine(delay=0.02)
    rows = [Row(HDFC, f"Co {i}") for i in range(5)]
    await collect(runner(eng, concurrency=2), rows, [q("c1"), q("c2")])
    assert eng.peak == 2


async def test_model_errors_are_retried_with_backoff():
    sleeps = []
    events = await collect(runner(FakeEngine(fail_times=2), sleeps=sleeps), ROWS[:1], [q("c1")])
    cell = next(e for e in events if e["type"] == "cell")
    assert cell["status"] == "answered" and cell["attempts"] == 3
    assert sleeps == sorted(sleeps) and len(sleeps) == 2 and sleeps[0] > 0


async def test_exhausted_retries_fail_closed():
    events = await collect(runner(FakeEngine(fail_times=9), sleeps=[]), ROWS[:1], [q("c1")])
    cell = next(e for e in events if e["type"] == "cell")
    assert (cell["status"], cell["reason"]) == ("not_disclosed", "model_error")


async def test_one_failing_cell_does_not_stop_the_others():
    events = await collect(runner(FakeEngine(raise_for="Bajaj")), ROWS, [q("c1")])
    by_row = {e["row"]: e for e in events if e["type"] == "cell"}
    assert by_row[BAJAJ]["status"] == "error" and "boom" not in str(by_row[BAJAJ])
    assert by_row[HDFC]["status"] == "answered"


async def test_metric_value_cell_needs_no_model():
    eng = FakeEngine()
    events = await collect(runner(eng), ROWS, [m("c1")])
    by_row = {e["row"]: e for e in events if e["type"] == "cell"}
    assert eng.calls == []
    assert by_row[HDFC]["value"] == "19509.96" and by_row[HDFC]["unit"] == "INR_CRORE"
    assert by_row[HDFC]["citations"] == [f"[{SHA[:16]}:2:270.76,360.96,300.54,365.84]"]
    assert by_row[BAJAJ]["status"] == "not_disclosed"


async def test_metric_operation_cell_carries_inputs_for_export():
    events = await collect(runner(), ROWS[:1], [m("c1", op="yoy")])
    cell = next(e for e in events if e["type"] == "cell")
    assert (cell["display"], cell["unit"]) == ("4.66", "percent")
    assert [i["fiscal_period"] for i in cell["inputs"]] == ["FY2027-Q2", "FY2026-Q2"]
    assert [i["value"] for i in cell["inputs"]] == ["19509.96", "18641.28"]


@pytest.mark.parametrize(
    ("rows", "cols"),
    [
        ([], [q("c1")]),
        (ROWS, []),
        (ROWS, [q("c1"), q("c1")]),
        ([Row(HDFC, "x")] * 11, [q("c1")]),
        (ROWS, [q(f"c{i}") for i in range(9)]),
        (
            ROWS,
            [
                Column(
                    "c1",
                    "x",
                    "metric",
                    metric="net_profit",
                    basis="standalone",
                    fiscal_period="FY2027-Q2",
                    op="eval",
                )
            ],
        ),
        (ROWS, [Column("c1", "x", "question", prompt="")]),
    ],
    ids=[
        "no rows",
        "no columns",
        "duplicate column",
        "too many rows",
        "too many columns",
        "unknown op",
        "empty prompt",
    ],
)
async def test_rejects_invalid_matrices(rows, cols):
    with pytest.raises(MatrixError):
        await collect(runner(), rows, cols)


def test_store_is_owner_only_and_expires():
    clock = [0.0]
    store = MatrixStore(ttl_seconds=60, clock=lambda: clock[0])
    mid = uuid.uuid4()
    OWNER = (None, "analyst-1")  # noqa: N806
    store.put(mid, OWNER, {"cells": []})
    assert store.get(mid, OWNER) == {"cells": []}
    assert store.get(mid, (None, "someone-else")) is None
    clock[0] = 61
    assert store.get(mid, OWNER) is None
