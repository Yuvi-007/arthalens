from decimal import Decimal
from pathlib import Path

import pytest
from docling_core.types.doc import (
    BoundingBox,
    ContentLayer,
    CoordOrigin,
    DocItemLabel,
    DoclingDocument,
    ProvenanceItem,
    Size,
    TableCell,
    TableData,
)
from retailedge_pipelines.chunking import chunk_document, speaker_role

H = 800


def prov(page, left, t, r, b):
    """Boxes given top-left for readability, stored bottom-left like Docling's PDF output."""
    box = BoundingBox(l=left, t=H - t, r=r, b=H - b, coord_origin=CoordOrigin.BOTTOMLEFT)
    return ProvenanceItem(page_no=page, bbox=box, charspan=(0, 0))


def doc(pages=2):
    d = DoclingDocument(name="t")
    for n in range(1, pages + 1):
        d.add_page(page_no=n, size=Size(width=600, height=H))
    return d


def cell(r, c, text, box=None):
    bbox = (
        BoundingBox(l=box[0], t=box[1], r=box[2], b=box[3], coord_origin=CoordOrigin.TOPLEFT)
        if box
        else None
    )
    return TableCell(
        text=text,
        bbox=bbox,
        start_row_offset_idx=r,
        end_row_offset_idx=r + 1,
        start_col_offset_idx=c,
        end_col_offset_idx=c + 1,
    )


def test_bbox_is_top_left_union_of_items_on_one_page():
    d = doc()
    d.add_text(label=DocItemLabel.TEXT, text="Alpha.", prov=prov(1, 50, 100, 300, 120))
    d.add_text(label=DocItemLabel.TEXT, text="Beta.", prov=prov(1, 40, 130, 320, 150))
    [c] = chunk_document(d)
    assert (c.page, c.x0, c.y0, c.x1, c.y1) == (1, 40, 100, 320, 150)
    assert c.text == "Alpha.\nBeta."


def test_chunks_never_cross_pages():
    d = doc()
    d.add_text(label=DocItemLabel.TEXT, text="On one.", prov=prov(1, 50, 100, 300, 120))
    d.add_text(label=DocItemLabel.TEXT, text="On two.", prov=prov(2, 50, 100, 300, 120))
    assert [(c.seq, c.page) for c in chunk_document(d)] == [(0, 1), (1, 2)]


def test_chunks_respect_size_limit_and_split_long_text():
    d = doc(1)
    long = " ".join(f"Sentence number {i} about deposits." for i in range(200))
    d.add_text(label=DocItemLabel.TEXT, text=long, prov=prov(1, 50, 100, 300, 700))
    chunks = chunk_document(d, max_chars=500)
    assert len(chunks) > 1
    assert all(len(c.text) <= 500 for c in chunks)
    assert " ".join(c.text for c in chunks).split() == long.split()
    assert {(c.x0, c.y0) for c in chunks} == {(50, 100)}


def test_headers_and_footers_are_skipped_and_heading_is_kept():
    d = doc(1)
    d.add_text(
        label=DocItemLabel.PAGE_HEADER,
        text="Confidential",
        prov=prov(1, 0, 0, 600, 10),
        content_layer=ContentLayer.FURNITURE,
    )
    d.add_heading(text="Asset quality", prov=prov(1, 50, 60, 300, 80))
    d.add_text(label=DocItemLabel.TEXT, text="GNPA fell.", prov=prov(1, 50, 100, 300, 120))
    [c] = chunk_document(d)
    assert "Confidential" not in c.text
    assert c.heading == "Asset quality"
    assert c.text == "Asset quality\nGNPA fell."


def test_numeric_table_becomes_markdown_chunk_with_table_box():
    d = doc(1)
    data = TableData(
        num_rows=2,
        num_cols=2,
        table_cells=[
            cell(0, 0, "Particulars"),
            cell(0, 1, "Q2"),
            cell(1, 0, "NII"),
            cell(1, 1, "100"),
        ],
    )
    d.add_table(data=data, prov=prov(1, 40, 200, 560, 400))
    [c] = chunk_document(d)
    assert c.kind == "table"
    assert "| NII" in c.text and "100" in c.text
    assert (c.x0, c.y0, c.x1, c.y1) == (40, 200, 560, 400)


def transcript():
    d = doc()
    d.add_text(
        label=DocItemLabel.TEXT,
        prov=prov(1, 50, 60, 500, 90),
        text="MANAGEMENT: MR. SASHIDHAR JAGDISHAN - MD AND CEO MR. SRINIVASAN VAIDYANATHAN - CFO",
    )
    first = TableData(
        num_rows=3,
        num_cols=2,
        table_cells=[
            cell(0, 0, "Moderator:", (70, 100, 116, 112)),
            cell(0, 1, "Welcome.", (180, 100, 530, 140)),
            cell(1, 0, "Sashidhar Jagdishan:", (70, 150, 153, 160)),
            cell(1, 1, "Deposits grew.", (180, 150, 530, 300)),
            cell(2, 0, "", None),
            cell(2, 1, "Margins held.", (178, 310, 530, 400)),
        ],
    )
    d.add_table(data=first, prov=prov(1, 60, 100, 540, 400))
    second = TableData(
        num_rows=2,
        num_cols=2,
        table_cells=[
            cell(0, 0, "", None),
            cell(0, 1, "And costs fell.", (178, 80, 530, 120)),
            cell(1, 0, "Mahrukh Adajania:", (70, 130, 150, 140)),
            cell(1, 1, "What about NIM?", (180, 130, 530, 170)),
        ],
    )
    d.add_table(data=second, prov=prov(2, 60, 80, 540, 170))
    return d


def test_transcript_rows_are_attributed_to_speakers_across_pages():
    chunks = [c for c in chunk_document(transcript()) if c.speaker]
    got = [(c.page, c.speaker, c.speaker_role, c.text) for c in chunks]
    assert got == [
        (1, "Moderator", "moderator", "Welcome."),
        (1, "Sashidhar Jagdishan", "management", "Deposits grew.\nMargins held."),
        (2, "Sashidhar Jagdishan", "management", "And costs fell."),
        (2, "Mahrukh Adajania", "analyst", "What about NIM?"),
    ]
    jagdishan = chunks[1]
    assert (jagdishan.x0, jagdishan.y0, jagdishan.x1, jagdishan.y1) == (70, 150, 530, 400)


@pytest.mark.parametrize(
    ("speaker", "role"),
    [
        ("Moderator", "moderator"),
        ("Srinivasan Vaidyanathan", "management"),
        ("Sashidhar Jagdishan", "management"),
        ("Mahrukh Adajania", "analyst"),
    ],
)
def test_speaker_role(speaker, role):
    roster = "MANAGEMENT: MR. SASHIDHAR JAGDISHAN - MD MR. SRINIVASAN VAIDYANATHAN - CFO"
    assert speaker_role(speaker, roster) == role


def test_sequence_is_deterministic():
    assert chunk_document(transcript()) == chunk_document(transcript())


SILVER = Path(__file__).resolve().parents[2] / "data" / "silver"
HDFC_RESULTS = (
    SILVER / "1a25f460842bbd8e3632a000cdbc625d7aa1ec2934d3b0d8b60d270bb33e3bdf.docling.json"
)


@pytest.mark.skipif(not HDFC_RESULTS.exists(), reason="Silver cache not built")
def test_real_results_chunks_fit_their_pages():
    d = DoclingDocument.load_from_json(HDFC_RESULTS)
    chunks = chunk_document(d)
    assert len(chunks) > 20
    for c in chunks:
        size = d.pages[c.page].size
        assert 0 <= c.x0 < c.x1 <= Decimal(str(size.width)) + 1
        assert 0 <= c.y0 < c.y1 <= Decimal(str(size.height)) + 1
        assert c.text.strip()
    assert any("83426.60" in c.text and c.page == 2 for c in chunks)
