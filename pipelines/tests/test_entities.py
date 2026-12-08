import pytest
from retailedge_pipelines.entities import SEED_COMPANIES, isin_is_valid


@pytest.mark.parametrize("isin", ["INE040A01034", "INE918I01026", "US0378331005"])
def test_valid_isin_checksums(isin):
    assert isin_is_valid(isin)


@pytest.mark.parametrize(
    "isin", ["INE040A01035", "INE918I01025", "INE04OA01034", "INE040A0103", "", "ine040a01034"]
)
def test_invalid_isins(isin):
    assert not isin_is_valid(isin)


def test_seed_companies_match_nse_equity_list():
    by_symbol = {t.symbol: c for c in SEED_COMPANIES for t in c.tickers}
    assert by_symbol["HDFCBANK"].isin == "INE040A01034"
    assert by_symbol["BAJAJFINSV"].isin == "INE918I01026"
    assert all(isin_is_valid(c.isin) for c in SEED_COMPANIES)
