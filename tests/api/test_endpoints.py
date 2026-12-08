import json
import time
import uuid

import jwt
import pytest
from fastapi.testclient import TestClient
from retailedge_api.auth import AUDIENCE, ISSUER
from retailedge_api.config import Settings
from retailedge_api.engine.retrieval import SearchResult
from retailedge_api.main import Services, create_app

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
    body = {
        "sub": "analyst-1",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(time.time()),
        "exp": int(time.time()) + 60,
    } | claims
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


class FakeLinks:
    def __init__(self, link=None, error=None):
        self.link, self.error, self.calls = link, error, []

    async def presign(self, doc_id, tenant):
        self.calls.append((doc_id, tenant))
        if self.error:
            raise self.error
        return self.link


def with_links(services, links, env="production"):
    services.documents = links
    settings = Settings(_env_file=None, jwt_secret=SECRET, app_env=env)
    return TestClient(create_app(settings, services), client=("127.0.0.1", 50000))


def test_document_url_requires_token(services):
    assert with_links(services, FakeLinks()).get(f"/v1/documents/{SHA[:16]}/url").status_code == 401


def test_document_url_uses_token_tenant_and_is_audited(services):
    from retailedge_api.documents import DocumentLink

    log, tenant = [], uuid.uuid4()
    services.audit = log.append
    links = FakeLinks(
        DocumentLink(SHA, "https://s3.test/x.pdf?sig=1", 300, "HDFC Bank", "results", "FY2027")
    )
    r = with_links(services, links).get(
        f"/v1/documents/{SHA[:16]}/url", headers=auth(tenant_id=str(tenant))
    )
    assert r.status_code == 200
    assert r.json() == {
        "doc_id": SHA,
        "url": "https://s3.test/x.pdf?sig=1",
        "expires_in": 300,
        "company": "HDFC Bank",
        "doc_type": "results",
        "fiscal_year": "FY2027",
    }
    assert links.calls == [(SHA[:16], tenant)]
    assert log[0]["event_type"] == "retrieval" and log[0]["payload"]["document"] == SHA


def test_invisible_document_is_404(services):
    r = with_links(services, FakeLinks()).get(f"/v1/documents/{SHA[:16]}/url", headers=auth())
    assert r.status_code == 404


def test_malformed_doc_id_is_422(services):
    r = with_links(services, FakeLinks(error=ValueError("bad"))).get(
        "/v1/documents/NOT-HEX/url", headers=auth()
    )
    assert r.status_code == 422


def test_dev_token_endpoint_absent_outside_dev(services):
    assert with_links(services, FakeLinks()).post("/v1/dev/token", json={}).status_code == 404


def test_dev_token_in_dev_mode_is_short_lived_and_valid(services):
    from retailedge_api.auth import verify_token

    tenant = str(uuid.uuid4())
    r = with_links(services, FakeLinks(), env="dev").post(
        "/v1/dev/token", json={"tenant_id": tenant}
    )
    assert r.status_code == 200
    principal = verify_token(r.json()["token"], SECRET)
    assert principal.subject == "dev-user" and str(principal.tenant_id) == tenant
    claims = jwt.decode(r.json()["token"], SECRET, algorithms=["HS256"], audience=AUDIENCE)
    assert claims["exp"] - time.time() <= 3600


def test_app_env_defaults_to_production():
    assert Settings(_env_file=None).app_env == "production"


def test_search_does_not_expose_storage_keys(services):
    body = client(services).post("/v1/search", json={"query": "gnpa"}, headers=auth()).json()
    assert all("s3_key" not in h for h in body["hits"])


@pytest.mark.parametrize("query", ["   ", "\t\n"])
def test_blank_search_query_is_422_not_500(services, query):
    assert (
        client(services).post("/v1/search", json={"query": query}, headers=auth()).status_code
        == 422
    )
