import pytest
from fastapi.testclient import TestClient
from retailedge_reranker.app import MAX_PASSAGES, create_app


class StubModel:
    """Scores by word overlap, so ordering tests run without the GPU model."""

    def predict(self, pairs, **_):
        return [len(set(q.lower().split()) & set(p.lower().split())) for q, p in pairs]


@pytest.fixture
def client():
    return TestClient(create_app(StubModel()))


def test_scores_align_with_passages(client):
    r = client.post(
        "/rerank",
        json={"query": "gross npa ratio", "passages": ["board met", "gross npa ratio fell"]},
    )
    assert r.status_code == 200
    scores = r.json()["scores"]
    assert len(scores) == 2 and scores[1] > scores[0]


def test_empty_passages_returns_empty(client):
    assert client.post("/rerank", json={"query": "x", "passages": []}).json() == {"scores": []}


@pytest.mark.parametrize(
    "body",
    [
        {"query": "", "passages": ["a"]},
        {"query": "x" * 2001, "passages": ["a"]},
        {"query": "x", "passages": ["a"] * (MAX_PASSAGES + 1)},
        {"query": "x", "passages": ["a" * 20001]},
        {"query": "x"},
    ],
)
def test_rejects_oversized_or_malformed_requests(client, body):
    assert client.post("/rerank", json=body).status_code == 422


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


@pytest.mark.gpu
def test_real_model_prefers_the_relevant_passage():
    from retailedge_reranker.app import load_model

    model = load_model()
    scores = model.predict(
        [
            ("What is HDFC Bank's gross NPA ratio?", "% of Gross NPAs to Gross Advances 1.11%"),
            (
                "What is HDFC Bank's gross NPA ratio?",
                "Dear Sir/Madam, this is for your information.",
            ),
        ]
    )
    assert scores[0] > scores[1]
