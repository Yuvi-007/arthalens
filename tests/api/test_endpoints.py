import json
import time
import uuid

import jwt
import pytest
from arthalens_api.config import Settings
from arthalens_api.engine.retrieval import SearchResult
from arthalens_api.main import Services, create_app
from fastapi.testclient import TestClient

SECRET = "k" * 40
SHA = "1a25f460842bbd8e" + "0" * 48
HIT = {
    "doc_id": SHA,
    "page": 2,
    "bbox": ["1.00", "2.00", "3.00", "4.00"],
    "text": "GNPA 1.11%",
    "doc_type": "results",
    "isin": "INE040A01034",
    "s3_key": "NSE/x.pdf",
    "score": 0.5,
}


class FakeRetriever:
    def __init__(self):
        self.tenants = []

    def search(self, query, tenant_id, limit=5, rerank=False, expand=True):
        self.tenants.append(tenant_id)
        return SearchResult([HIT], False, query)


class FakeEngine:
    def __init__(self):
        self.calls = []

    async def answer(self, question, tenant, as_of, request_id, actor="api"):
        self.calls.append((question, tenant, as_of, actor))
        yield {"type": "status", "stage": "retrieving"}
        yield {"type": "sentence", "text": "GNPA was 1.11%.", "citations": ["[x:2:1,2,3,4]"]}
        yield {"type": "done", "status": "answered", "dropped": 0, "request_id": str(request_id)}


@pytest.fixture
def services():
    return Services(
        retriever=FakeRetriever(), engine=FakeEngine(), audit=[].append, llm_name="fake"
    )


def client(services, secret=SECRET):
    settings = Settings(_env_file=None, jwt_secret=secret)
    return TestClient(create_app(settings, services))


def auth(**claims):
    body = {"sub": "analyst-1", "exp": int(time.time()) + 60} | claims
    return {"Authorization": f"Bearer {jwt.encode(body, SECRET, algorithm='HS256')}"}


@pytest.mark.parametrize("path", ["/v1/search", "/v1/ask"])
def test_requires_token(services, path):
    assert client(services).post(path, json={"query": "x", "question": "x"}).status_code == 401


def test_unconfigured_secret_fails_closed(services):
    r = client(services, secret="").post("/v1/search", json={"query": "x"}, headers=auth())
    assert r.status_code == 401


def test_search_uses_tenant_from_token_and_returns_citations(services):
    tenant = uuid.uuid4()
    r = client(services).post(
        "/v1/search", json={"query": "gnpa"}, headers=auth(tenant_id=str(tenant))
    )
    assert r.status_code == 200
    body = r.json()
    assert body["hits"][0]["citation"] == f"[{SHA[:16]}:2:1.00,2.00,3.00,4.00]"
    assert services.retriever.tenants == [tenant]


@pytest.mark.parametrize("extra", [{"tenant_id": str(uuid.uuid4())}, {"limit": 500}, {"query": ""}])
def test_search_rejects_tenant_in_body_and_bad_input(services, extra):
    r = client(services).post("/v1/search", json={"query": "gnpa"} | extra, headers=auth())
    assert r.status_code == 422


def test_search_is_audited(services):
    log = []
    services.audit = log.append
    client(services).post("/v1/search", json={"query": "gnpa"}, headers=auth())
    assert [e["event_type"] for e in log] == ["query", "retrieval"]
    assert log[0]["actor"] == "analyst-1"


def test_ask_streams_server_sent_events(services):
    tenant = uuid.uuid4()
    with client(services).stream(
        "POST", "/v1/ask", json={"question": "GNPA?"}, headers=auth(tenant_id=str(tenant))
    ) as r:
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("text/event-stream")
        events = [json.loads(line[5:]) for line in r.iter_lines() if line.startswith("data:")]
    assert [e["type"] for e in events] == ["status", "sentence", "done"]
    question, seen_tenant, _, actor = services.engine.calls[0]
    assert (question, seen_tenant, actor) == ("GNPA?", tenant, "analyst-1")


def test_ask_accepts_point_in_time_date(services):
    client(services).post(
        "/v1/ask", json={"question": "GNPA?", "as_of": "2026-10-20"}, headers=auth()
    )
    assert str(services.engine.calls[0][2]) == "2026-10-20"
