"""Silver -> chunks. Every chunk sits on one page with one top-left box (PDF points), so a
citation [doc_id:page:bbox] always points at a single highlightable region."""

import re
from dataclasses import dataclass, replace
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from docling_core.types.doc import (
    BoundingBox,
    CoordOrigin,
    DocItemLabel,
    DoclingDocument,
    PictureItem,
    TableItem,
    TextItem,
)

MAX_CHARS = 1200  # stays under bge-small's 512-token window even for number-heavy text
_HEADINGS = {DocItemLabel.SECTION_HEADER, DocItemLabel.TITLE}
_SPEAKER = re.compile(r"^(.{2,60}?)\s*:\s*$")


@dataclass(frozen=True)
class Chunk:
    seq: int
    page: int
    x0: Decimal
    y0: Decimal
    x1: Decimal
    y1: Decimal
    text: str
    kind: str  # "text" | "table"
    heading: str | None = None
    speaker: str | None = None
    speaker_role: str | None = None


@dataclass
class _Unit:
    page: int
    box: tuple[float, float, float, float]
    text: str
    kind: str
    heading: str | None
    speaker: str | None = None


def speaker_role(speaker: str, roster: str) -> str:
    if speaker.strip().lower() == "moderator":
        return "moderator"
    name = " ".join(speaker.lower().split())
    return "management" if name and name in " ".join(roster.lower().split()) else "analyst"


def _top_left(box: BoundingBox, page_height: float) -> tuple[float, float, float, float]:
    if box.coord_origin == CoordOrigin.BOTTOMLEFT:
        box = box.to_top_left_origin(page_height)
    return (min(box.l, box.r), min(box.t, box.b), max(box.l, box.r), max(box.t, box.b))


def _union(a: tuple[float, ...], b: tuple[float, ...]) -> tuple[float, float, float, float]:
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


def _speaker_rows(
    table: TableItem,
) -> list[tuple[str | None, str, BoundingBox | None, BoundingBox | None]] | None:
    """Two-column transcript layout: speaker | speech. None if the table is not one."""
    grid = table.data.grid
    if table.data.num_cols != 2 or not grid:
        return None
    names = [row[0].text.strip() for row in grid]
    if not any(names) or not all(not n or _SPEAKER.match(n) for n in names):
        return None
    rows = []
    for row in grid:
        match = _SPEAKER.match(row[0].text.strip())
        rows.append(
            (
                match.group(1) if match else None,
                row[1].text.strip(),
                row[0].bbox if match else None,
                row[1].bbox,
            )
        )
    return rows


def _units(doc: DoclingDocument) -> tuple[list[_Unit], str]:
    units: list[_Unit] = []
    roster = " ".join(t.text for t in doc.texts if "MANAGEMENT:" in t.text.upper())
    heading: str | None = None
    speaker: str | None = None
    for item, _level in doc.iterate_items():
        if isinstance(item, PictureItem) or not item.prov:
            continue
        prov = item.prov[0]
        height = doc.pages[prov.page_no].size.height
        item_box = _top_left(prov.bbox, height)
        if isinstance(item, TableItem):
            rows = _speaker_rows(item)
            if rows is None:
                text = item.export_to_markdown(doc=doc).strip()
                if text:
                    units.append(_Unit(prov.page_no, item_box, text, "table", heading))
                continue
            for name, speech, name_box, speech_box in rows:
                speaker = name or speaker
                if not speech:
                    continue
                box = _top_left(speech_box, height) if speech_box else item_box
                if name_box:
                    box = _union(box, _top_left(name_box, height))
                units.append(_Unit(prov.page_no, box, speech, "text", heading, speaker))
        elif isinstance(item, TextItem) and item.text.strip():
            if item.label in _HEADINGS:
                heading = item.text.strip()
                units.append(_Unit(prov.page_no, item_box, heading, "heading", heading))
            else:
                units.append(_Unit(prov.page_no, item_box, item.text.strip(), "text", heading))
    return units, roster


def _split(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    if "\n|" in text:  # markdown table: keep the header on every piece
        lines = text.splitlines()
        head, body = lines[:2], lines[2:]
        pieces, current = [], list(head)
        for line in body:
            if len("\n".join([*current, line])) > max_chars and len(current) > len(head):
                pieces.append("\n".join(current))
                current = [*head]
            current.append(line[: max_chars - len("\n".join(head)) - 1])
        pieces.append("\n".join(current))
        return pieces
    pieces, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}" if current else word
        if len(candidate) > max_chars and current:
            pieces.append(current)
            candidate = word
        current = candidate[:max_chars]
    if current:
        pieces.append(current)
    return pieces


def _decimal(value: float, rounding: str) -> Decimal:
    return Decimal(str(max(value, 0.0))).quantize(Decimal("0.01"), rounding)


def chunk_document(doc: DoclingDocument, max_chars: int = MAX_CHARS) -> list[Chunk]:
    units, roster = _units(doc)
    groups: list[_Unit] = []
    for unit in units:
        last = groups[-1] if groups else None
        joinable = (
            last is not None
            and unit.kind != "table"
            and last.kind != "table"
            and unit.kind != "heading"
            and last.page == unit.page
            and last.speaker == unit.speaker
            and len(last.text) + 1 + len(unit.text) <= max_chars
        )
        if joinable and last is not None:
            last.text = f"{last.text}\n{unit.text}"
            last.box = _union(last.box, unit.box)
            last.kind = "text"
        else:
            groups.append(replace(unit))
    chunks: list[Chunk] = []
    for group in groups:
        for piece in _split(group.text, max_chars):
            chunks.append(
                Chunk(
                    seq=len(chunks),
                    page=group.page,
                    x0=_decimal(group.box[0], ROUND_FLOOR),
                    y0=_decimal(group.box[1], ROUND_FLOOR),
                    x1=_decimal(group.box[2], ROUND_CEILING),
                    y1=_decimal(group.box[3], ROUND_CEILING),
                    text=piece,
                    kind="table" if group.kind == "table" else "text",
                    heading=group.heading,
                    speaker=group.speaker,
                    speaker_role=speaker_role(group.speaker, roster) if group.speaker else None,
                )
            )
    return chunks
