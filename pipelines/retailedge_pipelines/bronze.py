"""Bronze layer: immutable PDFs in S3 (SeaweedFS locally) plus their catalogue rows.
Every step is keyed by the file's SHA-256, so re-runs change nothing."""

import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import boto3
import psycopg
from botocore.config import Config
from botocore.exceptions import ClientError

from retailedge_pipelines.entities import Company, isin_is_valid
from retailedge_pipelines.settings import ROOT, PipelineSettings
from retailedge_pipelines.silver import sha256_file

MANIFEST = ROOT / "pipelines" / "seed" / "manifest.json"
SEED_DIR = ROOT / "data" / "seed"


@dataclass(frozen=True)
class DocumentRef:
    isin: str
    exchange: str
    fiscal_year: str
    doc_type: str
    sha256: str
    published_on: date


@dataclass(frozen=True)
class ManifestEntry:
    path: Path
    ref_fields: dict[str, Any] = field(hash=False)

    def ref(self) -> DocumentRef:
        return DocumentRef(sha256=sha256_file(self.path), **self.ref_fields)


def load_manifest(path: Path = MANIFEST, seed_dir: Path = SEED_DIR) -> list[ManifestEntry]:
    entries = []
    for row in json.loads(path.read_text(encoding="utf-8")):
        fields = {k: v for k, v in row.items() if k != "file"}
        fields["published_on"] = date.fromisoformat(fields["published_on"])
        entries.append(ManifestEntry(seed_dir / row["file"], fields))
    return entries


def bronze_key(ref: DocumentRef) -> str:
    """s3://retailedge-bronze/{exchange}/{isin}/{fiscal_year}/{doc_type}/{doc_id}.pdf"""
    if ref.exchange not in {"NSE", "BSE"}:
        raise ValueError(f"unknown exchange {ref.exchange!r}")
    if not isin_is_valid(ref.isin):
        raise ValueError(f"invalid ISIN {ref.isin!r}")
    if not re.fullmatch(r"FY\d{4}", ref.fiscal_year):
        raise ValueError(f"bad fiscal year {ref.fiscal_year!r}")
    if not re.fullmatch(r"[a-z][a-z_]{1,40}", ref.doc_type):
        raise ValueError(f"bad document type {ref.doc_type!r}")
    if not re.fullmatch(r"[0-9a-f]{64}", ref.sha256):
        raise ValueError("doc_id must be a lowercase SHA-256")
    return f"{ref.exchange}/{ref.isin}/{ref.fiscal_year}/{ref.doc_type}/{ref.sha256}.pdf"


def s3_client(settings: PipelineSettings) -> Any:
    local = bool(settings.s3_endpoint_url)
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url or None,
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id or None,
        aws_secret_access_key=settings.aws_secret_access_key.get_secret_value() or None,
        config=Config(
            signature_version="s3v4", s3={"addressing_style": "path" if local else "virtual"}
        ),
    )


def upload_pdf(client: Any, bucket: str, pdf: Path, ref: DocumentRef) -> bool:
    """Upload once. Returns False if the identical object is already there."""
    if sha256_file(pdf) != ref.sha256:
        raise ValueError(f"{pdf.name} does not match its recorded hash")
    key = bronze_key(ref)
    try:
        existing = client.head_object(Bucket=bucket, Key=key)
    except ClientError as error:
        if error.response["Error"]["Code"] not in {"404", "NoSuchKey", "NotFound"}:
            raise
    else:
        if existing.get("Metadata", {}).get("sha256") != ref.sha256:
            raise ValueError(f"{key} already holds different content; Bronze is immutable")
        return False
    with pdf.open("rb") as body:
        client.put_object(
            Bucket=bucket,
            Key=key,
            Body=body,
            ContentType="application/pdf",
            Metadata={"sha256": ref.sha256},
        )
    return True


def upsert_entities(conn: psycopg.Connection, companies: tuple[Company, ...]) -> None:
    with conn.transaction():
        for company in companies:
            conn.execute(
                "INSERT INTO companies (isin, name, sector) VALUES (%s, %s, %s)"
                " ON CONFLICT (isin) DO NOTHING",
                (company.isin, company.name, company.sector),
            )
            for ticker in company.tickers:
                # The exclusion constraint makes a repeated period a conflict, so this is a no-op.
                conn.execute(
                    "INSERT INTO ticker_history (isin, exchange, symbol, valid_from)"
                    " VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING",
                    (company.isin, ticker.exchange, ticker.symbol, ticker.valid_from),
                )


def register_document(conn: psycopg.Connection, ref: DocumentRef) -> int:
    with conn.transaction():
        row = conn.execute(
            """INSERT INTO documents
               (isin, exchange, fiscal_year, doc_type, sha256, s3_key, published_on)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (tenant_key, sha256) DO NOTHING RETURNING id""",
            (
                ref.isin,
                ref.exchange,
                ref.fiscal_year,
                ref.doc_type,
                ref.sha256,
                bronze_key(ref),
                ref.published_on,
            ),
        ).fetchone()
        if row is None:
            row = conn.execute(
                "SELECT id FROM documents WHERE tenant_id IS NULL AND sha256 = %s", (ref.sha256,)
            ).fetchone()
    assert row is not None  # noqa: S101  # nosec B101
    return int(row[0])
