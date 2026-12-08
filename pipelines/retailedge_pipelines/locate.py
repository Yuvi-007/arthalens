"""Find exact strings in a PDF's text layer and return their boxes in top-left PDF points.
Used to cite hand-checked facts and to verify any citation independently of Docling."""

from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path

import pypdfium2 as pdfium


@dataclass(frozen=True)
class Box:
    x0: Decimal
    y0: Decimal
    x1: Decimal
    y1: Decimal


def _box(left: float, bottom: float, right: float, top: float, height: float) -> Box:
    # Round outwards so the box always contains the glyphs.
    def down(v: float) -> Decimal:
        return Decimal(str(v)).quantize(Decimal("0.01"), ROUND_FLOOR)

    def up(v: float) -> Decimal:
        return Decimal(str(v)).quantize(Decimal("0.01"), ROUND_CEILING)

    return Box(down(left), down(height - top), up(right), up(height - bottom))


def find_text(pdf: Path, page_no: int, needle: str) -> list[Box]:
    document = pdfium.PdfDocument(pdf)
    try:
        page = document[page_no - 1]
        height = page.get_height()
        text_page = page.get_textpage()
        boxes = []
        searcher = text_page.search(needle, match_case=True, match_whole_word=True)
        while (found := searcher.get_next()) is not None:
            start, count = found
            rects = [text_page.get_charbox(i) for i in range(start, start + count)]
            left = min(r[0] for r in rects)
            bottom = min(r[1] for r in rects)
            right = max(r[2] for r in rects)
            top = max(r[3] for r in rects)
            boxes.append(_box(left, bottom, right, top, height))
        return boxes
    finally:
        document.close()


def text_in_box(pdf: Path, page_no: int, box: Box) -> str:
    document = pdfium.PdfDocument(pdf)
    try:
        page = document[page_no - 1]
        height = page.get_height()
        return (
            page.get_textpage()
            .get_text_bounded(
                left=float(box.x0),
                bottom=height - float(box.y1),
                right=float(box.x1),
                top=height - float(box.y0),
            )
            .strip()
        )
    finally:
        document.close()
