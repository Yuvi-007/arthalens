import io
import json
import time
import uuid

import jwt
import openpyxl
import pytest
from fastapi.testclient import TestClient
from retailedge_api.auth import AUDIENCE, ISSUER
from retailedge_api.config import Settings
from retailedge_api.engine.matrix import MatrixStore, Row
from retailedge_api.main import Services, create_app

SECRET = "k" * 40
HDFC = "INE040A01034"


class FakeRunner:
    def __init__(self):
        self.calls = []

    async def run(self, rows, columns, tenant, as_of, matrix_id, actor):
        self.calls.append((rows, columns, tenant, actor))
        for r in rows:
            for c in columns:
                yield {
                    "type": "cell",
                    "row": r.isin,
                    "col": c.id,
                    "status": "answered",
                    "op": "value",
                    "value": "10",
                    "display": "10",
                    "unit": "INR_CRORE",
                    "citations": [],
                    "inputs": [],
                }
        yield {"type": "done", "matrix_id": str(matrix_id), "cells": len(rows) * len(columns)}


async def companies(isins=None):
    known = [Row(HDFC, "HDFC Bank"), Row("INE918I01026", "Bajaj Finserv")]
    return [r for r in known if isins is None or r.isin in isins]


@pytest.fixture
def services():
    return Services(
        retriever=None,
        engine=None,
        audit=[].append,
        llm_name="fake-model",
        matrix=FakeRunner(),
        matrix_store=MatrixStore(),
        companies=companies,
    )


def client(services):
    return TestClient(create_app(Settings(_env_file=None, jwt_secret=SECRET), services))


def auth(sub="analyst-1", **claims):
    body = {
        "sub": sub,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(time.time()),
        "exp": int(time.time()) + 60,
    } | claims
    return {"Authorization": f"Bearer {jwt.encode(body, SECRET, algorithm='HS256')}"}


BODY = {
    "isins": [HDFC],
    "columns": [
        {
            "id": "np",
            "label": "Net profit",
            "kind": "metric",
            "metric": "net_profit",
            "basis": "standalone",
            "fiscal_period": "FY2027-Q2",
            "op": "value",
        }
    ],
}


def run_matrix(c, headers, body=BODY):
    with c.stream("POST", "/v1/matrix", json=body, headers=headers) as r:
        assert r.status_code == 200
        return [json.loads(line[5:]) for line in r.iter_lines() if line.startswith("data:")]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/v1/companies"),
        ("POST", "/v1/matrix"),
        ("POST", f"/v1/matrix/{uuid.uuid4()}/export"),
    ],
)
def test_requires_token(services, method, path):
    assert client(services).request(method, path, json=BODY).status_code == 401


def test_lists_indexed_companies(services):
    r = client(services).get("/v1/companies", headers=auth())
    assert r.json() == [
        {"isin": HDFC, "name": "HDFC Bank"},
        {"isin": "INE918I01026", "name": "Bajaj Finserv"},
    ]


def test_matrix_streams_cells_with_tenant_and_actor(services):
    tenant = uuid.uuid4()
    events = run_matrix(client(services), auth(tenant_id=str(tenant)))
    assert [e["type"] for e in events] == ["cell", "done"]
    rows, cols, seen_tenant, actor = services.matrix.calls[0]
    assert rows == [Row(HDFC, "HDFC Bank")] and cols[0].op == "value"
    assert (seen_tenant, actor) == (tenant, "analyst-1")


@pytest.mark.parametrize(
    "body",
    [
        {"isins": ["INE000000000"], "columns": BODY["columns"]},
        {"isins": [HDFC], "columns": [{"id": "x", "label": "x", "kind": "metric", "op": "eval"}]},
        {"isins": [HDFC], "columns": BODY["columns"], "tenant_id": str(uuid.uuid4())},
    ],
    ids=["unknown company", "bad column", "tenant in body"],
)
def test_rejects_invalid_matrix_requests(services, body):
    assert client(services).post("/v1/matrix", json=body, headers=auth()).status_code == 422


def test_export_only_for_the_owner(services):
    c = client(services)
    done = run_matrix(c, auth())[-1]
    path = f"/v1/matrix/{done['matrix_id']}/export"
    assert c.post(path, headers=auth(sub="someone-else")).status_code == 404
    r = c.post(path, headers=auth())
    assert r.status_code == 200
    assert r.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml"
    )
    assert (
        "attachment" in r.headers["content-disposition"]
        and ".xlsx" in r.headers["content-disposition"]
    )
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert wb["Matrix"].cell(2, 2).value == 10
    assert "fake-model" in [c.value for row in wb["Audit"].iter_rows() for c in row]


def test_export_of_unknown_matrix_is_404(services):
    assert (
        client(services).post(f"/v1/matrix/{uuid.uuid4()}/export", headers=auth()).status_code
        == 404
    )
