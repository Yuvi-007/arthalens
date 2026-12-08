"""Runs against the live local S3 server (docker compose up -d)."""

import uuid

import httpx
import pytest
from retailedge_api.config import Settings
from retailedge_api.storage import create_s3_client, ensure_bucket

ORIGIN = "http://localhost:5173"
BODY = bytes(range(256)) * 400


@pytest.fixture(scope="module")
def s3():
    settings = Settings()
    assert settings.s3_endpoint_url, "refusing to run against real AWS"
    client = create_s3_client(settings)
    bucket = f"test-{uuid.uuid4().hex}"
    ensure_bucket(client, bucket)
    client.put_object(Bucket=bucket, Key="a/b.pdf", Body=BODY, ContentType="application/pdf")
    yield client, bucket
    client.delete_object(Bucket=bucket, Key="a/b.pdf")
    client.delete_bucket(Bucket=bucket)


@pytest.fixture
def url(s3):
    client, bucket = s3
    return client.generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": "a/b.pdf"}, ExpiresIn=60
    )


def exposed(response):
    raw = response.headers.get("access-control-expose-headers", "")
    return {h.strip().lower() for h in raw.split(",")}


def test_ensure_bucket_is_idempotent(s3):
    client, bucket = s3
    ensure_bucket(client, bucket)
    rule = client.get_bucket_cors(Bucket=bucket)["CORSRules"][0]
    assert rule["AllowedOrigins"] == [ORIGIN]
    assert set(rule["AllowedMethods"]) == {"GET", "HEAD"}


def test_presigned_get_returns_pdf_bytes(url):
    r = httpx.get(url)
    assert (r.status_code, r.content) == (200, BODY)
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["accept-ranges"] == "bytes"


@pytest.mark.parametrize(
    ("spec", "expected", "content_range"),
    [
        ("bytes=0-99", BODY[:100], "bytes 0-99/102400"),
        ("bytes=65000-70000", BODY[65000:70001], "bytes 65000-70000/102400"),
        ("bytes=-50", BODY[-50:], "bytes 102350-102399/102400"),
    ],
)
def test_range_request(url, spec, expected, content_range):
    r = httpx.get(url, headers={"Range": spec, "Origin": ORIGIN})
    assert (r.status_code, r.content) == (206, expected)
    assert r.headers["content-range"] == content_range
    assert r.headers["content-length"] == str(len(expected))


def test_unsatisfiable_range(url):
    assert httpx.get(url, headers={"Range": "bytes=999999-"}).status_code == 416


def test_cors_exposes_range_headers_to_browser(url):
    r = httpx.get(url, headers={"Origin": ORIGIN, "Range": "bytes=0-9"})
    assert r.headers["access-control-allow-origin"] == ORIGIN
    assert {"accept-ranges", "content-range", "content-length"} <= exposed(r)


def test_cors_preflight_allows_range(url):
    r = httpx.options(
        url,
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "range",
        },
    )
    assert r.status_code in (200, 204)
    assert r.headers["access-control-allow-origin"] == ORIGIN
    assert "range" in r.headers["access-control-allow-headers"].lower()


def test_cors_denies_other_origin(url):
    r = httpx.get(url, headers={"Origin": "http://evil.test"})
    assert "access-control-allow-origin" not in r.headers


def test_cors_preflight_denies_write(url):
    r = httpx.options(url, headers={"Origin": ORIGIN, "Access-Control-Request-Method": "PUT"})
    assert "PUT" not in r.headers.get("access-control-allow-methods", "")


def test_unsigned_request_denied(url):
    assert httpx.get(url.split("?")[0]).status_code == 403


def test_tampered_signature_denied(url):
    assert httpx.get(url[:-4] + "0000").status_code == 403


def test_signature_is_bound_to_key(url):
    assert httpx.get(url.replace("b.pdf", "c.pdf")).status_code == 403


def test_expired_url_denied(s3):
    import time

    client, bucket = s3
    short = client.generate_presigned_url(
        "get_object", Params={"Bucket": bucket, "Key": "a/b.pdf"}, ExpiresIn=1
    )
    time.sleep(2.5)
    assert httpx.get(short).status_code == 403
