"""Runs against the real ingested data (python -m retailedge_pipelines.run first)."""

import re
import tempfile
from pathlib import Path

import httpx
import psycopg
import pytest
from retailedge_pipelines.bronze import s3_client
from retailedge_pipelines.index import citation, qdrant_client, search
from retailedge_pipelines.locate import Box, text_in_box

QUERIES = [
    ("What was HDFC Bank's gross NPA ratio?", "INE040A01034"),
    ("CASA ratio and deposit growth", None),
    ("Bajaj Finserv consolidated total income for the quarter", "INE918I01026"),
]


@pytest.fixture(scope="module")
def ingested(settings):
    client = qdrant_client(settings)
    if not client.collection_exists(settings.qdrant_collection):
        pytest.skip("run python -m retailedge_pipelines.run first")
    with psycopg.connect(settings.ingest_dsn()) as conn:
        yield client, conn


def words(text):
    return set(re.findall(r"[a-z]{4,}", text.lower()))


@pytest.mark.parametrize(("query", "isin"), QUERIES)
def test_hybrid_hit_resolves_to_s3_page_and_box(settings, ingested, query, isin):
    client, conn = ingested
    hits = search(client, settings.qdrant_collection, query, tenant_id=None, limit=5)
    assert hits
    if isin:
        assert hits[0]["isin"] == isin
    hit = hits[0]
    token = citation(hit)
    sha16, page, box = re.fullmatch(r"\[([0-9a-f]{16}):(\d+):([\d.,]+)\]", token).groups()

    # citation -> catalogue rows -> the exact Bronze object. A citation names a region; pieces of
    # a split table share their table's box, so several chunks can sit at the same location.
    x0, y0, x1, y1 = map(float, box.split(","))
    rows = conn.execute(
        """SELECT d.s3_key, c.content FROM documents d
           JOIN chunks c ON c.document_id = d.id
           WHERE d.sha256 LIKE %s AND c.page = %s
             AND c.x0 = %s AND c.y0 = %s AND c.x1 = %s AND c.y1 = %s""",
        (sha16 + "%", int(page), x0, y0, x1, y1),
    ).fetchall()
    assert {r[0] for r in rows} == {hit["s3_key"]}
    assert hit["text"] in {r[1] for r in rows}
    s3_key = hit["s3_key"]

    # the object a browser would stream: presigned URL with a range request
    url = s3_client(settings).generate_presigned_url(
        "get_object", Params={"Bucket": settings.s3_bucket, "Key": s3_key}, ExpiresIn=60
    )
    assert httpx.get(url, headers={"Range": "bytes=0-4"}).content == b"%PDF-"
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "doc.pdf"
        pdf.write_bytes(httpx.get(url).content)
        under_box = text_in_box(
            pdf, int(page), Box(*map(__import__("decimal").Decimal, box.split(",")))
        )
    # The PDF text under the box must largely match the chunk (OCR layers differ slightly).
    overlap = len(words(under_box) & words(hit["text"])) / max(len(words(hit["text"])), 1)
    assert overlap >= 0.6, (token, overlap)


def test_reingest_left_no_duplicates(settings, ingested):
    client, conn = ingested
    db_chunks = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
    assert client.count(settings.qdrant_collection, exact=True).count == db_chunks
    dupes = conn.execute(
        "SELECT count(*) FROM (SELECT sha256 FROM documents GROUP BY 1 HAVING count(*) > 1) d"
    ).fetchone()[0]
    assert dupes == 0
