import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from retailedge_api.config import Settings
from retailedge_api.main import create_app
from retailedge_api.storage import create_s3_client
from retailedge_api.tracing import create_langfuse


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


def settings(**values):
    return Settings(_env_file=None, **values)


def test_api_port_defaults_to_8001():
    assert settings().api_port == 8001


def test_model_choices():
    s = settings()
    assert s.embedding_model == "BAAI/bge-small-en-v1.5"
    assert s.reranker_model == "BAAI/bge-reranker-base"


def test_langfuse_keys_come_from_env(monkeypatch):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    monkeypatch.setenv("LANGFUSE_HOST", "https://us.cloud.langfuse.com")
    s = settings()
    assert s.langfuse_enabled
    assert s.langfuse_host == "https://us.cloud.langfuse.com"


def test_secret_is_masked_in_repr():
    assert "sk-test" not in repr(settings(langfuse_secret_key="sk-test"))


@pytest.mark.parametrize(
    ("public", "secret"), [("", ""), ("  ", "  "), ("pk-test", ""), ("", "sk-test")]
)
def test_tracing_is_off_unless_both_keys_set(public, secret):
    s = settings(langfuse_public_key=public, langfuse_secret_key=secret)
    assert create_langfuse(s) is None


def test_tracing_client_uses_configured_host_over_sdk_env(monkeypatch):
    monkeypatch.setenv("LANGFUSE_BASE_URL", "https://wrong.invalid")
    s = settings(
        langfuse_public_key="pk-test",
        langfuse_secret_key="sk-test",
        langfuse_host="http://127.0.0.1:9",
    )
    client = create_langfuse(s)
    assert client is not None
    assert client._base_url == "http://127.0.0.1:9"


def presign(s):
    return create_s3_client(s).generate_presigned_url(
        "get_object", Params={"Bucket": s.s3_bucket, "Key": "a.pdf"}
    )


KEYS = {"aws_access_key_id": "test", "aws_secret_access_key": "test"}


def test_empty_endpoint_targets_aws():
    url = presign(settings(s3_endpoint_url="", **KEYS))
    assert url.startswith("https://retailedge-bronze.s3.ap-south-1.amazonaws.com/")


def test_custom_endpoint_uses_path_style():
    url = presign(settings(s3_endpoint_url="http://localhost:9000", **KEYS))
    assert url.startswith("http://localhost:9000/retailedge-bronze/a.pdf?")


def test_partial_aws_keys_fail_at_startup():
    with pytest.raises(ValidationError):
        settings(aws_access_key_id="only-one")


def test_health():
    response = TestClient(create_app(settings())).get("/health")
    assert response.json() == {"status": "ok"}


def test_env_file_is_found_from_any_working_directory():
    from pathlib import Path

    env_file = Path(Settings.model_config["env_file"])
    assert env_file == Path(__file__).resolve().parents[2] / ".env"


def test_database_roles_are_separate_and_passwords_stay_masked():
    s = settings(retailedge_app_password="app-pw", retailedge_owner_password="owner-pw")
    assert s.app_database_url().username == "retailedge_app"
    assert s.owner_database_url().username == "retailedge_owner"
    assert s.app_database_url().port == 5434
    assert "app-pw" not in str(s.app_database_url())


def test_ingest_role_has_its_own_url():
    s = settings(retailedge_ingest_password="ingest-pw")
    assert s.ingest_database_url().username == "retailedge_ingest"
    assert "ingest-pw" not in str(s.ingest_database_url())
