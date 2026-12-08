"""Formula-native Excel export of a finished Research Matrix.

- Reported figures are real numbers (₹ crore format), never text.
- Growth and change columns are live Excel formulas over visible input columns, so an analyst
  can audit them; tests recompute the formulas and compare with the sandbox.
- Every figure and answer links to the app's citation view (`/?cite=`), never to a presigned
  S3 URL, which would expire and expose storage details.
- Answer text is always written as text: a sentence beginning with "=" cannot become a formula.
"""

import io
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

from openpyxl import Workbook
from openpyxl.cell.cell import Cell
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

CRORE = '"₹ "#,##0.00" Cr"'
PERCENT_POINTS = '0.00" pp"'
REPORTED_PERCENT = '0.00"%"'
NOT_DISCLOSED = "Not disclosed in indexed filings"
STATUS_TEXT = {
    "not_disclosed": NOT_DISCLOSED,
    "refused": "Refused (investment advice)",
    "error": "Could not compute",
}
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def app_link(app_base: str, citation: str) -> str:
    return f"{app_base.rstrip('/')}/?cite={quote(citation, safe='')}"


def _text(cell: Cell, value: str) -> None:
    """Write untrusted text so Excel never evaluates it (formula injection)."""
    if value.startswith(_FORMULA_START):
        value = "’" + value  # visible apostrophe-like mark; the cell stays plain text
    cell.value = value
    cell.data_type = "s"


def _append(ws: Any, values: list[Any]) -> None:
    """Append a row; every string goes through _text, so no label or name can become a formula."""
    row = ws.max_row + 1 if ws.max_row > 1 or ws.cell(1, 1).value is not None else 1
    for col, value in enumerate(values, start=1):
        cell = ws.cell(row, col)
        if isinstance(value, str):
            _text(cell, value)
        else:
            cell.value = value


def _number(cell: Cell, value: str, unit: str) -> None:
    cell.value = float(value)
    cell.number_format = CRORE if unit == "INR_CRORE" else REPORTED_PERCENT


def _link(cell: Cell, app_base: str, citations: list[str]) -> None:
    if citations:
        cell.hyperlink = app_link(app_base, citations[0])


def build_workbook(result: dict[str, Any], app_base: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    assert ws is not None  # noqa: S101  # nosec B101
    ws.title = "Matrix"
    headers = ["Company"]
    plan: list[tuple[dict[str, Any], str]] = []  # (column, role) per sheet column
    for col in result["columns"]:
        if col["kind"] == "question":
            headers.append(col["label"])
            plan.append((col, "text"))  # noqa: E702
        elif col["op"] == "value":
            headers.append(f"{col['label']} (₹ Cr)")
            plan.append((col, "value"))  # noqa: E702
        else:
            prior = "comparison"
            headers += [
                f"{col['label']}: {col['fiscal_period']} (₹ Cr)",
                f"{col['label']}: {prior}",
                col["label"],
            ]
            plan += [(col, "current"), (col, "prior"), (col, "formula")]
    _append(ws, headers)
    for c in ws[1]:
        c.font = Font(bold=True)

    sources: dict[str, dict[str, str]] = {}
    for r, row in enumerate(result["rows"], start=2):
        _text(ws.cell(r, 1), row["name"])
        col_index = 2
        for col, role in plan:
            cell = result["cells"].get(f"{row['isin']}|{col['id']}", {"status": "error"})
            target = ws.cell(r, col_index)
            for cite in cell.get("citations", []):
                sources.setdefault(cite, {"company": row["name"], "column": col["label"]})
            answered = cell.get("status") == "answered"
            if role == "text":
                text = (
                    " ".join(s["text"] for s in cell.get("sentences", []))
                    if answered
                    else STATUS_TEXT.get(cell.get("status", "error"), NOT_DISCLOSED)
                )
                _text(target, text)
                target.alignment = Alignment(wrap_text=True, vertical="top")
                _link(target, app_base, cell.get("citations", []))
            elif not answered:
                _text(target, STATUS_TEXT.get(cell.get("status", "error"), NOT_DISCLOSED))
            elif role == "value":
                _number(target, cell["value"], cell["unit"])
                _link(target, app_base, cell["citations"])
            elif role in ("current", "prior"):
                inp = cell["inputs"][0 if role == "current" else 1]
                _number(target, inp["value"], inp["unit"])
                _link(target, app_base, [inp["citation"]])
                if role == "prior":
                    _text(ws.cell(1, col_index), f"{col['label']}: {inp['fiscal_period']} (₹ Cr)")
            else:  # live formula over the two visible inputs to its left
                cur = f"{get_column_letter(col_index - 2)}{r}"
                pri = f"{get_column_letter(col_index - 1)}{r}"
                if cell["op"] in ("yoy", "qoq"):
                    target.value, target.number_format = f"={cur}/{pri}-1", "0.00%"
                else:
                    target.value, target.number_format = f"={cur}-{pri}", PERCENT_POINTS
            col_index += 1
    ws.freeze_panes = "B2"
    ws.column_dimensions["A"].width = 22
    for i in range(2, len(headers) + 1):
        ws.column_dimensions[get_column_letter(i)].width = 26

    src = wb.create_sheet("Sources")
    _append(
        src,
        [
            "Citation",
            "Company",
            "Matrix column",
            "Document",
            "Page",
            "x0",
            "y0",
            "x1",
            "y1",
            "Open in RetailEdge",
        ],
    )
    for cite, meta in sources.items():
        doc, page, box = cite.strip("[]").split(":")
        _append(
            src,
            [
                cite,
                meta["company"],
                meta["column"],
                doc,
                int(page),
                *map(float, box.split(",")),
                app_link(app_base, cite),
            ],
        )
        src.cell(src.max_row, 10).hyperlink = app_link(app_base, cite)

    audit = wb.create_sheet("Audit")
    for label, value in (
        ("Matrix id", result["matrix_id"]),
        ("Exported at (UTC)", datetime.now(UTC).isoformat(timespec="seconds")),
        ("Filings as of", result["as_of"]),
        ("Requested by", result["actor"]),
        ("Answer model", result.get("model", "")),
    ):
        _append(audit, [label, value])
    _append(audit, [])
    _append(audit, ["Company", "Column", "Status", "Attempts", "Request id"])
    for row in result["rows"]:
        for col in result["columns"]:
            cell = result["cells"].get(f"{row['isin']}|{col['id']}", {})
            _append(
                audit,
                [
                    row["name"],
                    col["label"],
                    cell.get("status", "error"),
                    cell.get("attempts", ""),
                    cell.get("request_id") or "",
                ],
            )

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
