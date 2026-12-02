"""Deterministic math sandbox. The LLM never does arithmetic: it may only name an operation
from the allow-list and the facts it applies to. Values come from point-in-time Gold facts,
the maths is exact Decimal, and every result carries the citations of its inputs."""

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Any, Protocol


class NotDisclosed(LookupError):
    """A required fact is not in the indexed filings as of the requested date."""


class MathError(ValueError):
    pass


@dataclass(frozen=True)
class FactRef:
    isin: str
    metric: str
    basis: str
    fiscal_period: str


@dataclass(frozen=True)
class Fact:
    ref: FactRef
    value: Decimal  # value_crores for money, the reported figure for PERCENT
    unit: str  # INR_CRORE | PERCENT
    doc_id: str
    page: int
    bbox: tuple[str, str, str, str]


@dataclass(frozen=True)
class MathResult:
    op: str
    value: Decimal
    unit: str  # percent | percentage_points | INR_CRORE | ratio
    formula: str
    inputs: list[Fact] = field(default_factory=list)

    @property
    def display(self) -> str:
        return str(self.value.quantize(Decimal("0.01"), ROUND_HALF_UP))


class FactSource(Protocol):
    async def get(self, ref: FactRef, as_of: date) -> Fact | None: ...


_PERIOD = re.compile(r"^FY(\d{4})(?:-(Q[1-4]|H[12]|9M))?$")


def _parse(period: str) -> tuple[int, str | None]:
    match = _PERIOD.match(period)
    if not match:
        raise MathError(f"bad fiscal period {period!r}")
    return int(match.group(1)), match.group(2)


def same_period_last_year(period: str) -> str:
    year, part = _parse(period)
    return f"FY{year - 1}" + (f"-{part}" if part else "")


def previous_quarter(period: str) -> str:
    year, part = _parse(period)
    if not part or not part.startswith("Q"):
        raise MathError("QoQ needs a quarterly period")
    quarter = int(part[1])
    return f"FY{year}-Q{quarter - 1}" if quarter > 1 else f"FY{year - 1}-Q4"


def _current_of_pair(a: FactRef, b: FactRef, op: str) -> FactRef:
    """Models often pass both periods to a one-fact operation. Accept that only when one is
    exactly the period the operation would derive from the other; otherwise refuse."""
    prior = previous_quarter if op == "qoq" else same_period_last_year
    same_series = (a.isin, a.metric, a.basis) == (b.isin, b.metric, b.basis)
    if same_series and prior(a.fiscal_period) == b.fiscal_period:
        return a
    if same_series and prior(b.fiscal_period) == a.fiscal_period:
        return b
    raise MathError(f"{op} takes one fact; the second must be its {op} comparison period")


class Sandbox:
    def __init__(self, facts: FactSource) -> None:
        self.facts = facts

    async def _get(self, ref: FactRef, as_of: date) -> Fact:
        fact = await self.facts.get(ref, as_of)
        if fact is None:
            raise NotDisclosed(f"{ref.metric} {ref.basis} {ref.fiscal_period} for {ref.isin}")
        return fact

    @staticmethod
    def _growth(current: Fact, base: Fact, op: str) -> MathResult:
        if current.unit == "PERCENT":
            raise MathError(f"{current.ref.metric} is a ratio; use change (percentage points)")
        if base.value <= 0:
            raise MathError("growth from a zero or negative base is not meaningful")
        value = (current.value / base.value - 1) * 100
        formula = f"({current.value} / {base.value} - 1) x 100"
        return MathResult(op, value, "percent", formula, [current, base])

    async def yoy(self, ref: FactRef, as_of: date) -> MathResult:
        prior = FactRef(ref.isin, ref.metric, ref.basis, same_period_last_year(ref.fiscal_period))
        return self._growth(await self._get(ref, as_of), await self._get(prior, as_of), "yoy")

    async def qoq(self, ref: FactRef, as_of: date) -> MathResult:
        prior = FactRef(ref.isin, ref.metric, ref.basis, previous_quarter(ref.fiscal_period))
        return self._growth(await self._get(ref, as_of), await self._get(prior, as_of), "qoq")

    async def change(self, ref: FactRef, as_of: date) -> MathResult:
        prior_ref = FactRef(
            ref.isin, ref.metric, ref.basis, same_period_last_year(ref.fiscal_period)
        )
        current, prior = await self._get(ref, as_of), await self._get(prior_ref, as_of)
        if current.unit != "PERCENT":
            raise MathError("change in percentage points applies to ratio metrics only")
        value = current.value - prior.value
        return MathResult(
            "change",
            value,
            "percentage_points",
            f"{current.value} - {prior.value}",
            [current, prior],
        )

    async def _pair(self, a: FactRef, b: FactRef, as_of: date) -> tuple[Fact, Fact]:
        if a.fiscal_period != b.fiscal_period or a.basis != b.basis or a.isin != b.isin:
            raise MathError("both facts must share company, basis and fiscal period")
        fa, fb = await self._get(a, as_of), await self._get(b, as_of)
        if fa.unit != fb.unit:
            raise MathError(f"unit mismatch: {fa.unit} vs {fb.unit}")
        return fa, fb

    async def difference(self, a: FactRef, b: FactRef, as_of: date) -> MathResult:
        fa, fb = await self._pair(a, b, as_of)
        unit = "percentage_points" if fa.unit == "PERCENT" else "INR_CRORE"
        return MathResult(
            "difference", fa.value - fb.value, unit, f"{fa.value} - {fb.value}", [fa, fb]
        )

    async def ratio(self, a: FactRef, b: FactRef, as_of: date) -> MathResult:
        fa, fb = await self._pair(a, b, as_of)
        if fb.value == 0:
            raise MathError("division by zero")
        return MathResult(
            "ratio", fa.value / fb.value, "ratio", f"{fa.value} / {fb.value}", [fa, fb]
        )

    async def cagr(self, ref: FactRef, years: int, as_of: date) -> MathResult:
        year, part = _parse(ref.fiscal_period)
        if part is not None:
            raise MathError("CAGR needs annual (FYyyyy) periods")
        if not 1 <= years <= 30:
            raise MathError("years must be between 1 and 30")
        start_ref = FactRef(ref.isin, ref.metric, ref.basis, f"FY{year - years}")
        end, start = await self._get(ref, as_of), await self._get(start_ref, as_of)
        if end.unit == "PERCENT" or start.value <= 0 or end.value <= 0:
            raise MathError("CAGR needs positive, non-ratio values")
        with localcontext() as ctx:
            ctx.prec = 34
            value = ((end.value / start.value) ** (Decimal(1) / Decimal(years)) - 1) * 100
        return MathResult(
            "cagr",
            value,
            "percent",
            f"(({end.value} / {start.value}) ^ (1/{years}) - 1) x 100",
            [end, start],
        )

    async def run(self, request: dict[str, Any], as_of: date) -> MathResult:
        """Entry point for LLM tool calls: {"op": name, "refs": [...], "years": n}."""
        op = request.get("op")
        try:
            refs = [
                FactRef(**{k: str(r[k]) for k in ("isin", "metric", "basis", "fiscal_period")})
                for r in request.get("refs", [])
            ]
        except (KeyError, TypeError) as error:
            raise MathError(f"malformed fact reference: {error}") from error
        single = {"yoy": self.yoy, "qoq": self.qoq, "change": self.change}
        double = {"difference": self.difference, "ratio": self.ratio}
        if op in single and len(refs) == 2:
            refs = [_current_of_pair(refs[0], refs[1], op)]
        if op in single and len(refs) == 1:
            return await single[op](refs[0], as_of)
        if op in double and len(refs) == 2:
            return await double[op](refs[0], refs[1], as_of)
        if op == "cagr" and len(refs) == 1:
            return await self.cagr(refs[0], int(request.get("years", 0)), as_of)
        raise MathError(f"unsupported operation {op!r} or wrong number of facts")
