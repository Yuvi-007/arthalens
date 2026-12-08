import time
import uuid

import jwt
import pytest
from retailedge_api.auth import AUDIENCE, ISSUER, AuthError, Principal, verify_token
from retailedge_api.engine.answer import ANSWER_SCHEMA, PLAN_SCHEMA
from retailedge_api.engine.llm import ExtractiveLLM, GeminiLLM

SECRET = "s" * 32


def token(**claims):
    body = {
        "sub": "analyst-1",
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": int(time.time()),
        "exp": int(time.time()) + 60,
    } | claims
    return jwt.encode(body, SECRET, algorithm="HS256")


def test_valid_token_without_tenant_is_public_only():
    assert verify_token(token(), SECRET) == Principal("analyst-1", None)


def test_tenant_comes_from_token():
    tenant = uuid.uuid4()
    assert verify_token(token(tenant_id=str(tenant)), SECRET).tenant_id == tenant


@pytest.mark.parametrize(
    "bad",
    [
        lambda: token(exp=int(time.time()) - 5),
        lambda: jwt.encode(
            jwt.decode(token(), options={"verify_signature": False}), "t" * 32, algorithm="HS256"
        ),
        lambda: jwt.encode({"sub": "x"}, SECRET, algorithm="HS256"),
        lambda: jwt.encode({"exp": int(time.time()) + 60}, SECRET, algorithm="HS256"),
        lambda: token(tenant_id="not-a-uuid"),
        lambda: jwt.encode({"sub": "x", "exp": int(time.time()) + 60}, None, algorithm="none"),
        lambda: "garbage",
    ],
    ids=["expired", "wrong key", "no exp", "no sub", "bad tenant", "alg none", "garbage"],
)
def test_rejects_bad_tokens(bad):
    with pytest.raises(AuthError):
        verify_token(bad(), SECRET)


def test_short_secret_is_refused():
    with pytest.raises(AuthError, match="secret"):
        verify_token(token(), "short")


PASSAGES = (
    "QUESTION: What is the gross NPA ratio?\n\nSOURCES:\n"
    "C1: The Board met on Monday. Gross NPA ratio was 1.11% at quarter end.\n"
    "C2: Deposits grew strongly.\n\nSANDBOX RESULTS:\nnone"
)


async def test_extractive_stand_in_plans_no_math_and_quotes_sources():
    llm = ExtractiveLLM()
    assert await llm.generate_json("", PASSAGES, PLAN_SCHEMA) == {"math": []}
    out = await llm.generate_json("", PASSAGES, ANSWER_SCHEMA)
    assert out["sentences"][0] == {
        "text": "Gross NPA ratio was 1.11% at quarter end.",
        "sources": ["C1"],
    }


class FakeModels:
    def __init__(self):
        self.kwargs = None

    async def generate_content(self, **kwargs):
        self.kwargs = kwargs

        class R:
            text = '{"math": []}'

        return R()


async def test_gemini_requests_json_with_schema_and_zero_temperature():
    models = FakeModels()
    llm = GeminiLLM(api_key="k", model="gemini-test", models=models)
    assert await llm.generate_json("sys", "prompt", PLAN_SCHEMA) == {"math": []}
    config = models.kwargs["config"]
    assert models.kwargs["model"] == "gemini-test"
    assert config.response_mime_type == "application/json"
    assert config.temperature == 0
    assert config.system_instruction == "sys"


@pytest.mark.parametrize(
    "prompt",
    [
        "QUESTION: What was Infosys's revenue?\n\nSOURCES:\nC1: REVENUE\nC2: Revenue grew.\n",
        "QUESTION: What is HDFC Bank's gross NPA ratio?\n\nSOURCES:\nC1: HDFC BANK\n",
    ],
    ids=["unindexed company", "header fragment"],
)
async def test_stand_in_needs_two_terms_and_a_real_sentence(prompt):
    assert (await ExtractiveLLM().generate_json("", prompt, ANSWER_SCHEMA)) == {"sentences": []}


def test_gemini_client_has_timeout_and_bounded_retries(monkeypatch):
    seen = {}

    class FakeClient:
        def __init__(self, api_key, http_options):
            seen["options"] = http_options

            class Aio:
                models = object()

            self.aio = Aio()

    import google.genai

    monkeypatch.setattr(google.genai, "Client", FakeClient)
    GeminiLLM(api_key="k", model="m")
    assert seen["options"].timeout == 60_000
    assert seen["options"].retry_options.attempts == 2
