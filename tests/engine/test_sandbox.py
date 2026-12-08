from datetime import date
from decimal import Decimal

import pytest
from retailedge_api.engine.sandbox import (
    Fact,
    FactRef,
    MathError,
    NotDisclosed,
    Sandbox,
    previous_quarter,
    same_period_last_year,
)

HDFC = "INE040A01034"
ASOF = date(2026, 11, 30)


def ref(metric, period="FY2027-Q2", basis="standalone"):
    return FactRef(HDFC, metric, basis, period)


VALUES = {
    ("net_profit", "FY2027-Q2"): ("19509.96", "INR_CRORE"),
    ("net_profit", "FY2026-Q2"): ("18641.28", "INR_CRORE"),
    ("net_profit", "FY2027-Q1"): ("19059.72", "INR_CRORE"),
    ("interest_earned", "FY2027-Q2"): ("83426.60", "INR_CRORE"),
    ("interest_earned", "FY2026-Q2"): ("76690.70", "INR_CRORE"),
    ("interest_expended", "FY2027-Q2"): ("48807.42", "INR_CRORE"),
    ("gross_npa_ratio", "FY2027-Q2"): ("1.11", "PERCENT"),
    ("gross_npa_ratio", "FY2026-Q2"): ("1.24", "PERCENT"),
    ("zero", "FY2027-Q2"): ("0", "INR_CRORE"),
    ("loss", "FY2026-Q2"): ("-5", "INR_CRORE"),
    ("loss", "FY2027-Q2"): ("10", "INR_CRORE"),
    ("revenue", "FY2022"): ("100", "INR_CRORE"),
    ("revenue", "FY2027"): ("200", "INR_CRORE"),
}


class MemoryFacts:
    def __init__(self):
        self.calls = []

    async def get(self, r, as_of):
        self.calls.append((r, as_of))
        found = VALUES.get((r.metric, r.fiscal_period))
        if not found or r.isin != HDFC or r.basis != "standalone":
            return None
        value, unit = found
        return Fact(r, Decimal(value), unit, "1a25f460842bbd8e" + "0" * 48, 2, ("1", "2", "3", "4"))


@pytest.fixture
def sandbox():
    return Sandbox(MemoryFacts())


@pytest.mark.parametrize(
    ("period", "expected"),
    [("FY2027-Q2", "FY2026-Q2"), ("FY2027-H1", "FY2026-H1"), ("FY2027", "FY2026")],
)
def test_same_period_last_year(period, expected):
    assert same_period_last_year(period) == expected


@pytest.mark.parametrize(
    ("period", "expected"), [("FY2027-Q2", "FY2027-Q1"), ("FY2027-Q1", "FY2026-Q4")]
)
def test_previous_quarter(period, expected):
    assert previous_quarter(period) == expected


async def test_yoy_percent(sandbox):
    result = await sandbox.yoy(ref("net_profit"), ASOF)
    assert result.display == "4.66"
    assert result.unit == "percent"
    assert [f.ref.fiscal_period for f in result.inputs] == ["FY2027-Q2", "FY2026-Q2"]
    assert "19509.96" in result.formula and "18641.28" in result.formula


async def test_yoy_interest_earned(sandbox):
    assert (await sandbox.yoy(ref("interest_earned"), ASOF)).display == "8.78"


async def test_qoq(sandbox):
    assert (await sandbox.qoq(ref("net_profit"), ASOF)).display == "2.36"


async def test_change_in_ratio_is_percentage_points(sandbox):
    result = await sandbox.change(ref("gross_npa_ratio"), ASOF)
    assert (result.display, result.unit) == ("-0.13", "percentage_points")


async def test_yoy_refuses_ratio_metrics(sandbox):
    with pytest.raises(MathError, match="percentage points"):
        await sandbox.yoy(ref("gross_npa_ratio"), ASOF)


async def test_difference(sandbox):
    result = await sandbox.difference(ref("interest_earned"), ref("interest_expended"), ASOF)
    assert (result.display, result.unit) == ("34619.18", "INR_CRORE")


async def test_ratio(sandbox):
    result = await sandbox.ratio(ref("interest_expended"), ref("interest_earned"), ASOF)
    assert (result.display, result.unit) == ("0.59", "ratio")


async def test_ratio_by_zero(sandbox):
    with pytest.raises(MathError, match="zero"):
        await sandbox.ratio(ref("net_profit"), ref("zero"), ASOF)


async def test_growth_from_negative_base_is_refused(sandbox):
    with pytest.raises(MathError, match="negative"):
        await sandbox.yoy(ref("loss"), ASOF)


async def test_mixed_units_refused(sandbox):
    with pytest.raises(MathError, match="unit"):
        await sandbox.difference(ref("net_profit"), ref("gross_npa_ratio"), ASOF)


async def test_mismatched_periods_refused(sandbox):
    with pytest.raises(MathError, match="period"):
        await sandbox.difference(ref("net_profit"), ref("net_profit", "FY2026-Q2"), ASOF)


async def test_cagr(sandbox):
    result = await sandbox.cagr(ref("revenue", "FY2027"), years=5, as_of=ASOF)
    assert (result.display, result.unit) == ("14.87", "percent")


async def test_cagr_needs_annual_periods(sandbox):
    with pytest.raises(MathError, match="annual"):
        await sandbox.cagr(ref("net_profit"), years=1, as_of=ASOF)


async def test_missing_fact_is_not_disclosed(sandbox):
    with pytest.raises(NotDisclosed):
        await sandbox.yoy(ref("net_profit", "FY2025-Q2"), ASOF)


async def test_every_read_is_point_in_time(sandbox):
    await sandbox.yoy(ref("net_profit"), date(2026, 10, 20))
    assert {as_of for _, as_of in sandbox.facts.calls} == {date(2026, 10, 20)}


async def test_run_dispatches_only_allowlisted_operations(sandbox):
    result = await sandbox.run({"op": "yoy", "refs": [ref("net_profit").__dict__]}, ASOF)
    assert result.display == "4.66"
    for op in ["__import__", "eval", "exec", "sum.__globals__"]:
        with pytest.raises(MathError, match="operation"):
            await sandbox.run({"op": op, "refs": []}, ASOF)


async def test_run_rejects_malformed_refs(sandbox):
    with pytest.raises(MathError):
        await sandbox.run({"op": "yoy", "refs": [{"isin": HDFC}]}, ASOF)


@pytest.mark.parametrize("op", ["yoy", "change"])
async def test_run_accepts_current_and_matching_prior_year(sandbox, op):
    metric = "net_profit" if op == "yoy" else "gross_npa_ratio"
    refs = [ref(metric).__dict__, ref(metric, "FY2026-Q2").__dict__]
    result = await sandbox.run({"op": op, "refs": refs}, ASOF)
    assert result.inputs[0].ref.fiscal_period == "FY2027-Q2"


async def test_run_accepts_prior_first(sandbox):
    refs = [ref("net_profit", "FY2026-Q2").__dict__, ref("net_profit").__dict__]
    assert (await sandbox.run({"op": "yoy", "refs": refs}, ASOF)).display == "4.66"


@pytest.mark.parametrize(
    "second",
    [
        ref("net_profit", "FY2025-Q2"),
        ref("interest_earned", "FY2026-Q2"),
        ref("net_profit", "FY2027-Q1"),
    ],
    ids=["two years back", "other metric", "previous quarter for yoy"],
)
async def test_run_rejects_second_ref_that_is_not_the_derived_prior(sandbox, second):
    with pytest.raises(MathError):
        await sandbox.run(
            {"op": "yoy", "refs": [ref("net_profit").__dict__, second.__dict__]}, ASOF
        )
