from datetime import date

import pytest
from retailedge_pipelines.bronze import (
    DocumentRef,
    bronze_key,
    load_manifest,
    register_document,
    upload_pdf,
    upsert_entities,
)
from retailedge_pipelines.entities import SEED_COMPANIES
from retailedge_pipelines.silver import sha256_file

HDFC = "INE040A01034"


def ref(sha="a" * 64, doc_type="results"):
    return DocumentRef(HDFC, "NSE", "FY2027", doc_type, sha, date(2026, 10, 17))


def test_bronze_key_follows_readme_layout():
    assert bronze_key(ref()) == f"NSE/{HDFC}/FY2027/results/{'a' * 64}.pdf"


@pytest.mark.parametrize(
    "bad",
    [
        {"exchange": "NYSE"},
        {"isin": "INE040A01035"},
        {"fiscal_year": "2027"},
        {"doc_type": "../x"},
        {"sha256": "A" * 64},
    ],
)
def test_bronze_key_rejects_unsafe_parts(bad):
    fields = ref().__dict__ | bad
    with pytest.raises(ValueError):
        bronze_key(DocumentRef(**fields))


def test_manifest_matches_seed_files():
    entries = load_manifest()
    assert len(entries) == 6
    assert {e.ref_fields["isin"] for e in entries} == {c.isin for c in SEED_COMPANIES}


def test_upload_is_idempotent_and_verified(s3, seed_pdf):
    client, bucket = s3
    sha = sha256_file(seed_pdf)
    document = ref(sha)
    assert upload_pdf(client, bucket, seed_pdf, document) is True
    assert upload_pdf(client, bucket, seed_pdf, document) is False
    objects = client.list_objects_v2(Bucket=bucket)["Contents"]
    assert [o["Key"] for o in objects] == [bronze_key(document)]
    head = client.head_object(Bucket=bucket, Key=bronze_key(document))
    assert head["Metadata"]["sha256"] == sha
    assert head["ContentType"] == "application/pdf"


def test_upload_refuses_file_that_does_not_match_its_hash(s3, seed_pdf):
    client, bucket = s3
    with pytest.raises(ValueError, match="hash"):
        upload_pdf(client, bucket, seed_pdf, ref("b" * 64))


def test_upload_refuses_to_overwrite_different_content(s3, seed_pdf, tmp_path):
    client, bucket = s3
    sha = sha256_file(seed_pdf)
    client.put_object(
        Bucket=bucket, Key=bronze_key(ref(sha)), Body=b"tampered", Metadata={"sha256": "x"}
    )
    with pytest.raises(ValueError, match="different"):
        upload_pdf(client, bucket, seed_pdf, ref(sha))


def test_entities_and_document_rows_are_idempotent(ingest):
    for _ in range(2):
        upsert_entities(ingest, SEED_COMPANIES)
        first = register_document(ingest, ref())
        second = register_document(ingest, ref())
    assert first == second
    counts = ingest.execute(
        "SELECT (SELECT count(*) FROM companies), (SELECT count(*) FROM ticker_history),"
        " (SELECT count(*) FROM documents)"
    ).fetchone()
    assert counts == (2, 2, 1)


def test_document_row_points_at_bronze_key(ingest):
    upsert_entities(ingest, SEED_COMPANIES)
    register_document(ingest, ref())
    key, tenant = ingest.execute("SELECT s3_key, tenant_id FROM documents").fetchone()
    assert (key, tenant) == (bronze_key(ref()), None)
