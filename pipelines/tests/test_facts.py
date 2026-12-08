from decimal import Decimal

import pytest
from retailedge_pipelines.bronze import load_manifest, register_document, upsert_entities
from retailedge_pipelines.entities import SEED_COMPANIES
from retailedge_pipelines.facts import insert_facts, load_seed_facts
from retailedge_pipelines.locate import text_in_box
from retailedge_pipelines.normalize import NormalizationError, parse_amount
from retailedge_pipelines.settings import ROOT

SEED = ROOT / "data" / "seed"
FACTS = load_seed_facts()


def test_seed_fact_file_is_complete():
    assert len(FACTS) == 16
    assert {f.basis for f in FACTS} == {"standalone", "consolidated"}
    assert {f.fiscal_period for f in FACTS} == {"FY2027-Q2", "FY2026-Q2"}


@pytest.mark.parametrize("fact", FACTS, ids=lambda f: f"{f.file[:5]}-{f.basis}-{f.metric}")
def test_citation_box_still_holds_recorded_text(fact):
    pdf = SEED / fact.file
    if not pdf.exists():
        pytest.skip("seed PDFs are not in the repo")
    assert text_in_box(pdf, fact.page, fact.box) == fact.text_layer


@pytest.mark.parametrize("fact", FACTS, ids=lambda f: f"{f.file[:5]}-{f.basis}-{f.metric}")
def test_text_layer_disagreements_are_explained(fact):
    try:
        agrees = parse_amount(fact.text_layer) == fact.original_value
    except NormalizationError:
        agrees = False
    assert agrees or fact.check


def test_crore_values_are_exact():
    by_key = {(f.file[:4], f.basis, f.metric): f for f in FACTS if f.fiscal_period == "FY2027-Q2"}
    assert by_key["hdfc", "standalone", "net_profit"].value_crores == Decimal("19509.96")
    assert by_key["hdfc", "standalone", "gross_npa_ratio"].value_crores is None
    assert by_key["baja", "consolidated", "total_income"].value_crores == Decimal("43415.65")


def test_insert_is_idempotent_and_point_in_time(ingest):
    upsert_entities(ingest, SEED_COMPANIES)
    doc_ids = {}
    for entry in load_manifest():
        if not entry.path.exists():
            pytest.skip("seed PDFs are not in the repo")
        doc_ids[entry.path.name] = register_document(ingest, entry.ref())
    assert insert_facts(ingest, FACTS, doc_ids) == 16
    assert insert_facts(ingest, FACTS, doc_ids) == 0
    rows = ingest.execute(
        "SELECT metric, basis, value_crores FROM facts_as_of('2026-10-17') ORDER BY 1, 2"
    ).fetchall()
    assert len(rows) == 12  # Bajaj Finserv published on 3 Nov, so not yet known on 17 Oct
    assert ("net_profit", "standalone", Decimal("19509.96")) in rows
    assert len(ingest.execute("SELECT * FROM facts_as_of('2026-11-03')").fetchall()) == 16
