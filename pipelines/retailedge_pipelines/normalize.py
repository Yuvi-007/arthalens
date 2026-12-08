"""Unit, basis and period normalisation. Anything ambiguous raises: a wrong number is worse
than a missing one."""

import re
from datetime import date
from decimal import Decimal, InvalidOperation


class NormalizationError(ValueError):
    pass


# Western (1,234,567) or Indian (12,34,567) grouping; anything else is rejected.
_NUMBER = re.compile(r"^-?(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3}|\d+)(?:\.\d+)?$")
_CURRENCY = re.compile(r"^(?:₹|`|rs\.?|inr)\s*", re.IGNORECASE)


def parse_amount(text: str) -> Decimal:
    raw = text.strip().rstrip("%").strip()
    raw = _CURRENCY.sub("", raw).strip()
    negative = raw.startswith("(") and raw.endswith(")")
    if negative:
        raw = raw[1:-1].strip()
    if not _NUMBER.match(raw) or (negative and raw.startswith("-")):
        raise NormalizationError(f"not an unambiguous amount: {text!r}")
    try:
        value = Decimal(raw.replace(",", ""))
    except InvalidOperation as error:
        raise NormalizationError(f"not a number: {text!r}") from error
    return -value if negative else value


_UNITS = {
    "USD_MILLION": r"(?:us\$|usd)\s*(?:in\s+)?mn|(?:us\$|usd)\s*(?:in\s+)?million",
    "INR_CRORE": r"\bcrores?\b|\bcr\b",
    "INR_LAKH": r"\blakhs?\b|\blacs?\b",
    "INR_BILLION": r"\bbillions?\b|\bbn\b",
    "INR_MILLION": r"\bmillions?\b|\bmn\b",
    "PERCENT": r"%|\bper\s*cent\b",
}


def detect_unit(text: str) -> str | None:
    lowered = text.lower()
    found = {unit for unit, pattern in _UNITS.items() if re.search(pattern, lowered)}
    if "USD_MILLION" in found:
        found.discard("INR_MILLION")
    if len(found) > 1:
        raise NormalizationError(f"mixed units in {text!r}: {sorted(found)}")
    return found.pop() if found else None


_FACTORS = {
    "INR": Decimal("0.0000001"),
    "INR_LAKH": Decimal("0.01"),
    "INR_CRORE": Decimal(1),
    "INR_MILLION": Decimal("0.1"),
    "INR_BILLION": Decimal(100),
}


def to_crores(value: Decimal, unit: str, fx_rate_inr: Decimal | None = None) -> Decimal | None:
    """Mirror of the financial_facts.unit_conversion check, so rows are accepted as written."""
    if unit == "USD_MILLION":
        if fx_rate_inr is None or fx_rate_inr <= 0:
            raise NormalizationError("USD amounts need a positive INR exchange rate")
        return value * fx_rate_inr * Decimal("0.1")
    if fx_rate_inr is not None:
        raise NormalizationError(f"{unit} takes no exchange rate")
    if unit == "PERCENT":
        return None
    if unit not in _FACTORS:
        raise NormalizationError(f"unknown unit {unit!r}")
    return value * _FACTORS[unit]


def detect_basis(text: str) -> str | None:
    lowered = text.lower()
    found = {b for b in ("standalone", "consolidated") if b in lowered}
    if len(found) > 1:
        raise NormalizationError(f"both bases mentioned in {text!r}")
    return found.pop() if found else None


_PERIOD_ENDS = {
    "quarter": {(6, 30): "Q1", (9, 30): "Q2", (12, 31): "Q3", (3, 31): "Q4"},
    "half": {(9, 30): "H1"},
    "nine_months": {(12, 31): "9M"},
    "year": {(3, 31): ""},
}


def fiscal_period(end: date, kind: str) -> str:
    """Indian fiscal years run April to March and are named by the year they end in."""
    label = _PERIOD_ENDS.get(kind, {}).get((end.month, end.day))
    if label is None:
        raise NormalizationError(f"{end} does not end a {kind}")
    fiscal_year = end.year + 1 if end.month >= 4 else end.year
    return f"FY{fiscal_year}" + (f"-{label}" if label else "")
