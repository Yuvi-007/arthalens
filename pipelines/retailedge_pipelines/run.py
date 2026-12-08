"""Seed-first ingestion: data/seed PDFs -> Bronze (S3) -> Silver (Docling) -> Gold
(Postgres chunks + facts, Qdrant hybrid index). Safe to re-run: every step is keyed by
the file's SHA-256 and inserts nothing it already has."""

import psycopg

from retailedge_pipelines.bronze import (
    bronze_key,
    load_manifest,
    register_document,
    s3_client,
    upload_pdf,
    upsert_entities,
)
from retailedge_pipelines.chunking import chunk_document
from retailedge_pipelines.entities import SEED_COMPANIES
from retailedge_pipelines.facts import insert_facts, load_seed_facts
from retailedge_pipelines.index import (
    IndexedDocument,
    ensure_collection,
    index_chunks,
    qdrant_client,
    write_chunks,
)
from retailedge_pipelines.settings import PipelineSettings
from retailedge_pipelines.silver import load_or_convert


def main() -> dict[str, int]:
    settings = PipelineSettings()
    s3 = s3_client(settings)
    qdrant = qdrant_client(settings)
    ensure_collection(qdrant, settings.qdrant_collection)
    totals = {"uploaded": 0, "chunks_inserted": 0, "points_upserted": 0, "facts_inserted": 0}
    doc_ids: dict[str, int] = {}
    with psycopg.connect(settings.ingest_dsn()) as conn:
        upsert_entities(conn, SEED_COMPANIES)
        for entry in load_manifest():
            ref = entry.ref()
            totals["uploaded"] += upload_pdf(s3, settings.s3_bucket, entry.path, ref)
            doc_id = register_document(conn, ref)
            doc_ids[entry.path.name] = doc_id
            chunks = chunk_document(load_or_convert(entry.path))
            totals["chunks_inserted"] += write_chunks(conn, doc_id, chunks)
            indexed = IndexedDocument(
                ref.sha256, doc_id, ref.isin, ref.doc_type, bronze_key(ref), None
            )
            totals["points_upserted"] += index_chunks(
                qdrant, settings.qdrant_collection, indexed, chunks
            )
            print(f"{entry.path.name}: {len(chunks)} chunks", flush=True)
        totals["facts_inserted"] = insert_facts(conn, load_seed_facts(), doc_ids)
    return totals


if __name__ == "__main__":
    print(main())
