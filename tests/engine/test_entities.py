import pytest
from retailedge_api.engine.entities import EntityResolver, load_listed_companies

HDFC, BAJAJ = "INE040A01034", "INE918I01026"
INDEXED = {
    HDFC: ["HDFC Bank", "HDFCBANK", "HDFC", "HDFC ERGO", "HDB Financial"],
    BAJAJ: [
        "Bajaj Finserv",
        "BAJAJFINSV",
        "Bajaj Life",
        "Bajaj General",
        "Bajaj Finance",
        "Bajaj AMC",
    ],
}
LISTED = [
    ("INFY", "Infosys Limited"),
    ("RELIANCE", "Reliance Industries Limited"),
    ("BAJFINANCE", "Bajaj Finance Limited"),
    ("HDFCLIFE", "HDFC Life Insurance Company Limited"),
    ("INDIANB", "Indian Bank"),
    ("ITC", "ITC Limited"),
    ("HDFCBANK", "HDFC Bank Limited"),
]


@pytest.fixture
def resolver():
    return EntityResolver(INDEXED, LISTED)


@pytest.mark.parametrize(
    ("question", "isins"),
    [
        ("What is HDFC Bank's gross NPA ratio?", {HDFC}),
        ("HDFC GNPA", {HDFC}),
        ("hdfcbank capital adequacy", {HDFC}),
        ("What stake does the bank hold in HDFC ERGO?", {HDFC}),
        ("Bajaj Life VNB", {BAJAJ}),
        ("Bajaj Finance AUM growth", {BAJAJ}),
        ("Compare HDFC Bank and Bajaj Finserv income", {HDFC, BAJAJ}),
        ("What is the CASA ratio?", set()),
    ],
)
def test_resolves_indexed_companies(resolver, question, isins):
    scope = resolver.resolve(question)
    assert scope.isins == isins and scope.unindexed == []


@pytest.mark.parametrize(
    ("question", "name"),
    [
        ("What was Infosys's revenue?", "Infosys Limited"),
        ("Infosys revenue growth", "Infosys Limited"),
        ("Reliance Industries debt", "Reliance Industries Limited"),
        ("What did INFY report?", "Infosys Limited"),
        ("Compare HDFC Bank with Infosys", "Infosys Limited"),
    ],
)
def test_detects_listed_companies_we_do_not_index(resolver, question, name):
    assert name in resolver.resolve(question).unindexed


@pytest.mark.parametrize(
    "question",
    [
        "How is Indian banking doing?",
        "What itc means here",
        "Is the reliance on deposits rising?",
        "What did HDFC Life contribute to HDFC Bank's profit?",
    ],
)
def test_no_false_unindexed_matches(resolver, question):
    assert resolver.resolve(question).unindexed == []


def test_lowercase_symbols_do_not_match(resolver):
    assert resolver.resolve("is infy a word").unindexed == []


def test_load_listed_companies_reads_nse_csv(tmp_path):
    csv = tmp_path / "EQUITY_L.csv"
    csv.write_text(
        "SYMBOL,NAME OF COMPANY, SERIES, DATE OF LISTING, PAID UP VALUE, MARKET LOT, ISIN NUMBER, FACE VALUE\n"
        "INFY,Infosys Limited,EQ,08-FEB-1995,5,1,INE009A01021,5\n"
    )
    assert load_listed_companies(csv) == [("INFY", "Infosys Limited")]
    assert load_listed_companies(tmp_path / "missing.csv") == []
