import uuid
from decimal import Decimal

import pytest
from retailedge_pipelines.chunking import Chunk
from retailedge_pipelines.index import (
    IndexedDocument,
    citation,
    ensure_collection,
    index_chunks,
    point_id,
    qdrant_client,
    search,
    write_chunks,
)

SHA = "1a25f460842bbd8e3632a000cdbc625d7aa1ec2934d3b0d8b60d270bb33e3bdf"
PUBLIC = IndexedDocument(SHA, 1, "INE040A01034", "results", "NSE/x/FY2027/results/a.pdf", None)
PRIVATE = IndexedDocument("b" * 64, 2, "INE040A01034", "broker_note", "t/x.pdf", uuid.uuid4())


def chunk(seq, text, page=2):
    d = Decimal
    return Chunk(seq, page, d("40.5"), d("100"), d("560"), d("180.25"), text, "text", "Results")


CHUNKS = [
    chunk(0, "Gross NPA ratio was 1.11% and net NPA 0.37% at quarter end."),
    chunk(1, "Deposits grew strongly with CASA ratio at 34%."),
    chunk(2, "The Board approved the unaudited financial results."),
]


@pytest.fixture
def qdrant(settings):
    client = qdrant_client(settings)
    name = f"test_{uuid.uuid4().hex}"
    ensure_collection(client, name)
    yield client, name
    client.delete_collection(name)


def test_citation_format():
    hit = {"doc_id": SHA, "page": 14, "bbox": ["40.50", "100.00", "560.00", "180.25"]}
    assert citation(hit) == f"[{SHA[:16]}:14:40.50,100.00,560.00,180.25]"


def test_point_ids_are_deterministic():
    assert point_id(SHA, 3) == point_id(SHA, 3) != point_id(SHA, 4)


def test_ensure_collection_is_idempotent(qdrant):
    client, name = qdrant
    ensure_collection(client, name)
    info = client.get_collection(name)
    assert info.config.params.vectors["dense"].size == 384
    assert "bm25" in info.config.params.sparse_vectors


def test_reindex_creates_no_duplicates(qdrant):
    client, name = qdrant
    assert index_chunks(client, name, PUBLIC, CHUNKS) == 3
    assert index_chunks(client, name, PUBLIC, CHUNKS) == 0  # nothing re-embedded
    assert client.count(name, exact=True).count == 3


def test_hybrid_search_returns_citation_fields(qdrant):
    client, name = qdrant
    index_chunks(client, name, PUBLIC, CHUNKS)
    [top, *_] = search(client, name, "gross NPA net NPA quarter end", tenant_id=None)
    assert top["text"].startswith("Gross NPA")
    assert (top["doc_id"], top["page"], top["s3_key"]) == (SHA, 2, PUBLIC.s3_key)
    assert top["bbox"] == ["40.50", "100.00", "560.00", "180.25"]


def test_exact_jargon_is_found_by_bm25(qdrant):
    client, name = qdrant
    index_chunks(client, name, PUBLIC, CHUNKS)
    assert search(client, name, "CASA", tenant_id=None)[0]["text"].startswith("Deposits")


@pytest.mark.parametrize("viewer", [None, "other"])
def test_private_points_are_invisible_to_others(qdrant, viewer):
    client, name = qdrant
    index_chunks(client, name, PRIVATE, [chunk(0, "Secret broker note on GNPA ratio.")])
    index_chunks(client, name, PUBLIC, CHUNKS)
    tenant = uuid.uuid4() if viewer else None
    hits = search(client, name, "secret broker note GNPA", tenant_id=tenant, limit=10)
    assert all(h["tenant_id"] is None for h in hits)


def test_owner_tenant_sees_private_and_public(qdrant):
    client, name = qdrant
    index_chunks(client, name, PRIVATE, [chunk(0, "Secret broker note on GNPA ratio.")])
    index_chunks(client, name, PUBLIC, CHUNKS)
    hits = search(client, name, "secret broker note", tenant_id=PRIVATE.tenant_id, limit=10)
    assert {h["tenant_id"] for h in hits} == {str(PRIVATE.tenant_id), None}


def test_write_chunks_is_idempotent(ingest):
    from datetime import date

    from retailedge_pipelines.bronze import DocumentRef, register_document, upsert_entities
    from retailedge_pipelines.entities import SEED_COMPANIES

    upsert_entities(ingest, SEED_COMPANIES)
    doc_id = register_document(
        ingest, DocumentRef("INE040A01034", "NSE", "FY2027", "results", SHA, date(2026, 10, 17))
    )
    assert write_chunks(ingest, doc_id, CHUNKS) == 3
    assert write_chunks(ingest, doc_id, CHUNKS) == 0
    assert ingest.execute("SELECT count(*) FROM chunks WHERE tenant_id IS NULL").fetchone() == (3,)
