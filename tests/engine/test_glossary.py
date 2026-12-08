import pytest
from retailedge_api.engine.glossary import expand_query


@pytest.mark.parametrize(
    ("query", "added"),
    [
        ("HDFC GNPA", "gross non-performing assets gross NPA"),
        ("HDFC NIM", "net interest margin"),
        ("Bajaj Life VNB", "value of new business"),
        ("HDFC LCR", "liquidity coverage ratio"),
        ("CASA trend", "current account savings account"),
        ("PAT growth", "profit after tax"),
        ("what is the CRAR", "capital adequacy ratio"),
    ],
)
def test_abbreviations_are_expanded_not_replaced(query, added):
    expanded = expand_query(query)
    assert expanded.startswith(query)
    assert added in expanded


@pytest.mark.parametrize("query", ["nimble growth", "pathway", "casablanca", "HDFC Bank deposits"])
def test_only_whole_words_expand(query):
    assert expand_query(query) == query


def test_each_expansion_added_once():
    assert expand_query("GNPA and GNPA").count("gross NPA") == 1
