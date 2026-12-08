import time
import uuid

import jwt
import pytest
from fastapi.testclient import TestClient
from retailedge_api.auth import AUDIENCE, ISSUER
from retailedge_api.config import Settings
from retailedge_api.main import Services, create_app
from retailedge_api.ratelimit import MemoryRateLimiter, RateLimitUnavailable, RedisRateLimiter
from test_endpoints import FakeEngine, FakeRetriever

SECRET = "k" * 40


def auth(sub="analyst-1", **claims):
    body = {
        "sub": sub,
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(time.time()),
        "exp": int(time.time()) + 60,
    } | claims
    return {"Authorization": f"Bearer {jwt.encode(body, SECRET, algorithm='HS256')}"}


async def _no_companies(isins=None):
    return []  # matrix requests then fail validation (422), after the limit check


def client(limiter, **limits):
    settings = Settings(
        _env_file=None,
        jwt_secret=SECRET,
        rate_limit_ask_per_minute=2,
        rate_limit_search_per_minute=2,
        rate_limit_matrix_per_hour=1,
        **limits,
    )
    services = Services(
        retriever=FakeRetriever(),
        engine=FakeEngine(),
        audit=[].append,
        llm_name="fake",
        limiter=limiter,
        companies=_no_companies,
    )
    return TestClient(create_app(settings, services))


@pytest.mark.parametrize(
    ("path", "body"), [("/v1/ask", {"question": "GNPA?"}), ("/v1/search", {"query": "gnpa"})]
)
def test_third_call_in_a_minute_is_429_with_retry_after(path, body):
    c = client(MemoryRateLimiter())
    assert [c.post(path, json=body, headers=auth()).status_code for _ in range(2)] == [200, 200]
    r = c.post(path, json=body, headers=auth())
    assert r.status_code == 429
    assert 0 < int(r.headers["Retry-After"]) <= 60


def test_limits_are_per_user_and_tenant():
    c = client(MemoryRateLimiter())
    for _ in range(2):
        c.post("/v1/search", json={"query": "x"}, headers=auth())
    assert (
        c.post("/v1/search", json={"query": "x"}, headers=auth(sub="someone-else")).status_code
        == 200
    )
    other_tenant = auth(tenant_id=str(uuid.uuid4()))
    assert c.post("/v1/search", json={"query": "x"}, headers=other_tenant).status_code == 200


def test_matrix_has_its_own_hourly_limit():
    c = client(MemoryRateLimiter())
    body = {
        "isins": ["INE040A01034"],
        "columns": [{"id": "a", "label": "a", "kind": "question", "prompt": "q"}],
    }
    first = c.post("/v1/matrix", json=body, headers=auth())
    assert first.status_code != 429
    r = c.post("/v1/matrix", json=body, headers=auth())
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 60


def test_limiter_outage_fails_closed():
    class Broken:
        async def hit(self, key, limit, window):
            raise RateLimitUnavailable("redis down")

    assert (
        client(Broken()).post("/v1/search", json={"query": "x"}, headers=auth()).status_code == 503
    )


async def test_redis_limiter_counts_and_expires():
    s = Settings()
    limiter = RedisRateLimiter(s.redis_url())
    key = f"test:{uuid.uuid4()}"
    results = [await limiter.hit(key, 2, 2) for _ in range(3)]
    assert [ok for ok, _ in results] == [True, True, False]
    assert 0 < results[2][1] <= 2
    await limiter.close()


async def test_redis_limiter_reports_outage():
    limiter = RedisRateLimiter("redis://:wrong@127.0.0.1:1/0")
    with pytest.raises(RateLimitUnavailable):
        await limiter.hit("k", 1, 1)
    await limiter.close()
