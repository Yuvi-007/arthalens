import io
import uuid
from decimal import ROUND_HALF_UP, Decimal

import formulas
import openpyxl
import pytest
from retailedge_api.export import build_workbook

HDFC, BAJAJ = "INE040A01034", "INE918I01026"
SHA = "1a25f460842bbd8e" + "0" * 48
C_NP = f"[{SHA[:16]}:2:270.76,360.96,300.54,365.84]"
C_NP_PRIOR = f"[{SHA[:16]}:2:380.92,360.72,409.92,365.60]"
C_GNPA = f"[{SHA[:16]}:21:112.11,447.22,491.51,583.11]"
APP = "http://localhost:5173"


def inp(period, value, cite, unit="INR_CRORE", metric="net_profit"):
    return {
        "metric": metric,
        "fiscal_period": period,
        "basis": "standalone",
        "value": value,
        "unit": unit,
        "citation": cite,
    }


RESULT = {
    "matrix_id": str(uuid.UUID(int=7)),
    "as_of": "2026-12-01",
    "actor": "analyst-1",
    "model": "gemini-3.5-flash-lite",
    "rows": [{"isin": HDFC, "name": "HDFC Bank"}, {"isin": BAJAJ, "name": "Bajaj Finserv"}],
    "columns": [
        {
            "id": "q",
            "label": "Gross NPA ratio",
            "kind": "question",
            "prompt": "What is the gross NPA ratio?",
        },
        {
            "id": "np",
            "label": "Net profit Q2 FY27",
            "kind": "metric",
            "metric": "net_profit",
            "basis": "standalone",
            "fiscal_period": "FY2027-Q2",
            "op": "value",
        },
        {
            "id": "yoy",
            "label": "Net profit YoY",
            "kind": "metric",
            "metric": "net_profit",
            "basis": "standalone",
            "fiscal_period": "FY2027-Q2",
            "op": "yoy",
        },
    ],
    "cells": {
        f"{HDFC}|q": {
            "status": "answered",
            "sentences": [{"text": "Gross NPA ratio was 1.11%.", "citations": [C_GNPA]}],
            "citations": [C_GNPA],
            "attempts": 1,
            "request_id": "r1",
        },
        f"{HDFC}|np": {
            "status": "answered",
            "op": "value",
            "value": "19509.96",
            "display": "19509.96",
            "unit": "INR_CRORE",
            "citations": [C_NP],
            "inputs": [inp("FY2027-Q2", "19509.96", C_NP)],
        },
        f"{HDFC}|yoy": {
            "status": "answered",
            "op": "yoy",
            "value": "4.659909",
            "display": "4.66",
            "unit": "percent",
            "citations": [C_NP, C_NP_PRIOR],
            "inputs": [
                inp("FY2027-Q2", "19509.96", C_NP),
                inp("FY2026-Q2", "18641.28", C_NP_PRIOR),
            ],
        },
        f"{BAJAJ}|q": {
            "status": "answered",
            "sentences": [
                {"text": '=HYPERLINK("http://evil.test","click")', "citations": [C_GNPA]}
            ],
            "citations": [C_GNPA],
            "attempts": 2,
            "request_id": "r2",
        },
        f"{BAJAJ}|np": {"status": "not_disclosed", "citations": []},
        f"{BAJAJ}|yoy": {"status": "error", "reason": "MathError", "citations": []},
    },
}


@pytest.fixture(scope="module")
def book():
    data = build_workbook(RESULT, APP)
    return data, openpyxl.load_workbook(io.BytesIO(data))


def cell_by_header(ws, row, header):
    for col in range(1, ws.max_column + 1):
        if ws.cell(1, col).value == header:
            return ws.cell(row, col)
    raise KeyError(header)


def test_sheets(book):
    assert book[1].sheetnames == ["Matrix", "Sources", "Audit"]


def test_figure_cells_are_real_numbers_in_crores_with_app_links(book):
    ws = book[1]["Matrix"]
    c = cell_by_header(ws, 2, "Net profit Q2 FY27 (₹ Cr)")
    assert c.value == pytest.approx(19509.96) and c.data_type == "n"
    assert "₹" in c.number_format and "Cr" in c.number_format
    assert c.hyperlink.target.startswith(f"{APP}/?cite=")


def test_growth_is_a_live_formula_over_visible_inputs(book):
    ws = book[1]["Matrix"]
    current = cell_by_header(ws, 2, "Net profit YoY: FY2027-Q2 (₹ Cr)")
    prior = cell_by_header(ws, 2, "Net profit YoY: FY2026-Q2 (₹ Cr)")
    growth = cell_by_header(ws, 2, "Net profit YoY")
    assert growth.value == f"={current.coordinate}/{prior.coordinate}-1"
    assert growth.number_format == "0.00%"


def test_formulas_compute_the_same_values_as_the_sandbox(book, tmp_path):
    data, wb = book
    path = tmp_path / "matrix.xlsx"
    path.write_bytes(data)
    solution = formulas.ExcelModel().loads(str(path)).finish().calculate()
    growth = cell_by_header(wb["Matrix"], 2, "Net profit YoY")
    key = next(k for k in solution if k.upper().endswith(f"MATRIX'!{growth.coordinate}"))
    computed = Decimal(str(solution[key].value[0, 0])) * 100
    assert computed.quantize(Decimal("0.01"), ROUND_HALF_UP) == Decimal(
        RESULT["cells"][f"{HDFC}|yoy"]["display"]
    )


def test_text_answers_cannot_become_formulas(book):
    ws = book[1]["Matrix"]
    c = cell_by_header(ws, 3, "Gross NPA ratio")
    assert c.data_type == "s"
    assert not str(c.value).startswith("=")


def test_unanswered_cells_say_why(book):
    ws = book[1]["Matrix"]
    assert (
        cell_by_header(ws, 3, "Net profit Q2 FY27 (₹ Cr)").value
        == "Not disclosed in indexed filings"
    )
    assert cell_by_header(ws, 3, "Net profit YoY").value == "Could not compute"


def test_sources_list_every_citation_once(book):
    ws = book[1]["Sources"]
    cites = [ws.cell(r, 1).value for r in range(2, ws.max_row + 1)]
    assert sorted(cites) == sorted({C_GNPA, C_NP, C_NP_PRIOR})
    assert all(
        str(ws.cell(r, ws.max_column).value).startswith(f"{APP}/?cite=")
        for r in range(2, ws.max_row + 1)
    )


def test_audit_sheet_records_the_run(book):
    ws = book[1]["Audit"]
    text = " ".join(str(c.value) for row in ws.iter_rows() for c in row if c.value is not None)
    for expected in (
        RESULT["matrix_id"],
        "analyst-1",
        "2026-12-01",
        "gemini-3.5-flash-lite",
        "r1",
        "r2",
    ):
        assert expected in text


def test_no_presigned_links_leak_into_the_file(book):
    import zipfile

    data, _ = book
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = b"".join(z.read(name) for name in z.namelist())
    assert b"X-Amz" not in xml and b":8333" not in xml and b"retailedge-bronze" not in xml


def test_labels_company_names_and_actor_cannot_become_formulas():
    import copy

    evil = '=HYPERLINK("http://evil.test","Click")'
    r = copy.deepcopy(RESULT)
    r["columns"][0]["label"] = evil
    r["rows"][0]["name"] = "+cmd|' /C calc'!A0"
    r["actor"] = "@SUM(1)"
    wb = openpyxl.load_workbook(io.BytesIO(build_workbook(r, APP)))
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    assert cell.value.startswith(("=C", "=D", "=E", "=F", "=G", "=H")), (
                        ws.title,
                        cell.value,
                    )
                if isinstance(cell.value, str) and cell.data_type != "f":
                    assert not cell.value.startswith(("=", "+", "-", "@")), (ws.title, cell.value)
