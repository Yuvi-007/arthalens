from datetime import date
from decimal import Decimal

import pytest
from retailedge_pipelines.normalize import (
    NormalizationError,
    detect_basis,
    detect_unit,
    fiscal_period,
    parse_amount,
    to_crores,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("83426.60", "83426.60"),
        ("83,426.60", "83426.60"),
        ("1,23,456.78", "123456.78"),
        ("12,34,56,789", "123456789"),
        ("123,456,789.5", "123456789.5"),
        ("(1,234.50)", "-1234.50"),
        ("-12.3", "-12.3"),
        ("₹ 1,234", "1234"),
        ("Rs. 99.9", "99.9"),
        ("` 45.10", "45.10"),
        (" 0.00 ", "0.00"),
        ("1.24%", "1.24"),
    ],
)
def test_parse_amount(text, expected):
    assert parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize(
    "text",
    ["79362,78", "", "-", "NA", "n.a.", "1.2.3", "12,34", "1,2345", "--5", "(5", "1e5", "nan"],
)
def test_parse_amount_rejects_ambiguous_text(text):
    with pytest.raises(NormalizationError):
        parse_amount(text)


@pytest.mark.parametrize(
    ("header", "unit"),
    [
        ("(₹ in crore)", "INR_CRORE"),
        ("` in Crore", "INR_CRORE"),
        ("Rs. in Crores", "INR_CRORE"),
        ("(₹ in lakh)", "INR_LAKH"),
        ("Rs. lakhs", "INR_LAKH"),
        ("₹ in million", "INR_MILLION"),
        ("Rs in Billion", "INR_BILLION"),
        ("US$ million", "USD_MILLION"),
        ("Gross NPA (%)", "PERCENT"),
        ("Particulars", None),
    ],
)
def test_detect_unit(header, unit):
    assert detect_unit(header) == unit


def test_detect_unit_rejects_mixed_units():
    with pytest.raises(NormalizationError):
        detect_unit("₹ in crore except figures in lakh")


@pytest.mark.parametrize(
    ("unit", "value", "fx", "crores"),
    [
        ("INR", "10000000", None, "1"),
        ("INR_LAKH", "12345.67", None, "123.4567"),
        ("INR_CRORE", "-5.25", None, "-5.25"),
        ("INR_MILLION", "15", None, "1.5"),
        ("INR_BILLION", "2", None, "200"),
        ("USD_MILLION", "10", "83.5", "83.5"),
        ("PERCENT", "1.24", None, None),
    ],
)
def test_to_crores_matches_database_rule(unit, value, fx, crores):
    fx = fx and Decimal(fx)
    expected = crores and Decimal(crores)
    assert to_crores(Decimal(value), unit, fx) == expected


@pytest.mark.parametrize(
    ("unit", "fx"), [("USD_MILLION", None), ("INR_CRORE", Decimal(83)), ("BANANAS", None)]
)
def test_to_crores_rejects_bad_fx_or_unit(unit, fx):
    with pytest.raises(NormalizationError):
        to_crores(Decimal(1), unit, fx)


@pytest.mark.parametrize(
    ("text", "basis"),
    [
        ("Unaudited Standalone Financial Results for the quarter", "standalone"),
        ("STATEMENT OF CONSOLIDATED FINANCIAL RESULTS", "consolidated"),
        ("Segment information", None),
    ],
)
def test_detect_basis(text, basis):
    assert detect_basis(text) == basis


def test_detect_basis_rejects_both():
    with pytest.raises(NormalizationError):
        detect_basis("standalone and consolidated results")


@pytest.mark.parametrize(
    ("end", "kind", "period"),
    [
        (date(2026, 9, 30), "quarter", "FY2027-Q2"),
        (date(2026, 6, 30), "quarter", "FY2027-Q1"),
        (date(2026, 12, 31), "quarter", "FY2027-Q3"),
        (date(2027, 3, 31), "quarter", "FY2027-Q4"),
        (date(2026, 9, 30), "half", "FY2027-H1"),
        (date(2026, 12, 31), "nine_months", "FY2027-9M"),
        (date(2027, 3, 31), "year", "FY2027"),
    ],
)
def test_fiscal_period(end, kind, period):
    assert fiscal_period(end, kind) == period


@pytest.mark.parametrize(
    ("end", "kind"),
    [(date(2026, 9, 29), "quarter"), (date(2026, 6, 30), "half"), (date(2026, 9, 30), "year")],
)
def test_fiscal_period_rejects_non_period_ends(end, kind):
    with pytest.raises(NormalizationError):
        fiscal_period(end, kind)
