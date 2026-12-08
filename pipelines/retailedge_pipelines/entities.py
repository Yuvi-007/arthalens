"""Seed entity master. ISINs, symbols and listing dates are from NSE's EQUITY_L.csv
(checked 2026-12-02). BSE codes are left out until verified from an exchange source."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Ticker:
    exchange: str
    symbol: str
    valid_from: date


@dataclass(frozen=True)
class Company:
    isin: str
    name: str
    sector: str
    tickers: tuple[Ticker, ...]


SEED_COMPANIES = (
    Company(
        "INE040A01034",
        "HDFC Bank Limited",
        "Banks",
        (Ticker("NSE", "HDFCBANK", date(1995, 11, 8)),),
    ),
    Company(
        "INE918I01026",
        "Bajaj Finserv Limited",
        "Financial services holding company",
        (Ticker("NSE", "BAJAJFINSV", date(2008, 5, 26)),),
    ),
)


def isin_is_valid(isin: str) -> bool:
    """ISO 6166 check digit: letters become numbers (A=10), then the Luhn check."""
    if len(isin) != 12 or not isin[:2].isalpha() or not isin.isalnum() or not isin.isupper():
        return False
    if not isin[-1].isdigit():
        return False
    digits = "".join(str(int(ch, 36)) for ch in isin)
    total = 0
    for position, char in enumerate(reversed(digits)):
        n = int(char)
        if position % 2 == 1:
            n *= 2
            n = n - 9 if n > 9 else n
        total += n
    return total % 10 == 0
