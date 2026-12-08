"""Findings L1 (dev token only on loopback), L5 (matrices keyed by tenant and user) and L6
(JWT issuer, audience, issued-at and a lifetime cap)."""

import time
import uuid

import jwt
import pytest
from fastapi.testclient import TestClient
from retailedge_api.auth import AUDIENCE, ISSUER, MAX_LIFETIME, AuthError, mint_token, verify_token
from retailedge_api.config import Settings
from retailedge_api.engine.matrix import MatrixStore
from retailedge_api.main import Services, create_app

SECRET = "s" * 32


def raw(**overrides):
    now = int(time.time())
    body = {"sub": "analyst-1", "iss": ISSUER, "aud": AUDIENCE, "iat": now, "exp": now + 60}
    body |= overrides
    return jwt.encode({k: v for k, v in body.items() if v is not None}, SECRET, algorithm="HS256")


def test_well_formed_token_is_accepted():
    assert verify_token(raw(), SECRET).subject == "analyst-1"


@pytest.mark.parametrize(
    "overrides",
    [
        {"iss": None},
        {"iss": "someone-else"},
        {"aud": None},
        {"aud": "another-api"},
        {"iat": None},
        {"iat": int(time.time()) + 600},
        {"exp": int(time.time()) + MAX_LIFETIME + 3600},
    ],
    ids=["no iss", "wrong iss", "no aud", "wrong aud", "no iat", "issued in future", "too long"],
)
def test_tokens_missing_or_breaking_the_contract_are_rejected(overrides):
    with pytest.raises(AuthError):
        verify_token(raw(**overrides), SECRET)


def test_minted_tokens_verify_and_carry_the_tenant():
    tenant = uuid.uuid4()
    principal = verify_token(mint_token("dev-user", SECRET, tenant, ttl=600), SECRET)
    assert principal.subject == "dev-user" and principal.tenant_id == tenant


def test_matrix_store_is_keyed_by_tenant_and_user():
    store, mid = MatrixStore(), uuid.uuid4()
    tenant_a, tenant_b = uuid.uuid4(), uuid.uuid4()
    store.put(mid, (tenant_a, "analyst-1"), {"cells": []})
    assert store.get(mid, (tenant_a, "analyst-1")) == {"cells": []}
    assert store.get(mid, (tenant_b, "analyst-1")) is None  # same user name, other tenant
    assert store.get(mid, (None, "analyst-1")) is None
    assert store.get(mid, (tenant_a, "analyst-2")) is None


def dev_app(api_host="127.0.0.1", client_host="127.0.0.1"):
    settings = Settings(_env_file=None, jwt_secret=SECRET, app_env="dev", api_host=api_host)
    services = Services(retriever=None, engine=None, audit=[].append, llm_name="fake")
    return TestClient(create_app(settings, services), client=(client_host, 50000))


@pytest.mark.parametrize("host", ["127.0.0.1", "::1"])
def test_dev_token_is_served_to_loopback_callers(host):
    r = dev_app(client_host=host).post("/v1/dev/token", json={})
    assert r.status_code == 200
    assert verify_token(r.json()["token"], SECRET).subject == "dev-user"


def test_dev_token_refuses_remote_callers():
    assert dev_app(client_host="192.168.1.20").post("/v1/dev/token", json={}).status_code == 403


@pytest.mark.parametrize("api_host", ["0.0.0.0", "192.168.1.5", "::"])  # noqa: S104 - under test
def test_dev_token_route_is_absent_when_the_api_listens_beyond_loopback(api_host):
    r = dev_app(api_host=api_host).post("/v1/dev/token", json={})
    assert r.status_code == 404
