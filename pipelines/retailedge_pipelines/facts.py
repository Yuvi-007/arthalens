"""Gold facts from the hand-checked seed file (pipelines/seed/facts.json)."""

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import psycopg

from retailedge_pipelines.locate import Box
from retailedge_pipelines.normalize import parse_amount, to_crores
from retailedge_pipelines.settings import ROOT

FACTS_FILE = ROOT / "pipelines" / "seed" / "facts.json"


@dataclass(frozen=True)
class SeedFact:
    file: str
    page: int
    metric: str
    fiscal_period: str
    basis: str
    unit: str
    original_value: Decimal
    value_crores: Decimal | None
    text_layer: str
    box: Box
    check: str | None


def load_seed_facts(path: Path = FACTS_FILE) -> list[SeedFact]:
    facts = []
    for row in json.loads(path.read_text(encoding="utf-8"))["facts"]:
        value = parse_amount(row["value"])
        facts.append(
            SeedFact(
                file=row["file"],
                page=row["page"],
                metric=row["metric"],
                fiscal_period=row["fiscal_period"],
                basis=row["basis"],
                unit=row["unit"],
                original_value=value,
                value_crores=to_crores(value, row["unit"]),
                text_layer=row["text_layer"],
                box=Box(*(Decimal(v) for v in row["bbox"])),
                check=row.get("check"),
            )
        )
    return facts


def insert_facts(conn: psycopg.Connection, facts: list[SeedFact], doc_ids: dict[str, int]) -> int:
    """Append-only: a re-run inserts nothing. Returns the number of new rows."""
    inserted = 0
    with conn.transaction():
        for f in facts:
            cursor = conn.execute(
                """INSERT INTO financial_facts
                   (isin, metric, fiscal_period, basis, as_of_date, original_value, original_unit,
                    value_crores, source_document_id, page, x0, y0, x1, y1)
                   SELECT d.isin, %s, %s, %s, d.published_on, %s, %s, %s, d.id, %s, %s, %s, %s, %s
                   FROM documents d WHERE d.id = %s
                   ON CONFLICT DO NOTHING""",
                (
                    f.metric,
                    f.fiscal_period,
                    f.basis,
                    f.original_value,
                    f.unit,
                    f.value_crores,
                    f.page,
                    f.box.x0,
                    f.box.y0,
                    f.box.x1,
                    f.box.y1,
                    doc_ids[f.file],
                ),
            )
            inserted += cursor.rowcount
    return inserted
