import json
import uuid

import httpx
import pytest
from retailedge_api.engine.retrieval import Retriever, tenant_filter


def test_public_only_filter_without_tenant():
    flt = tenant_filter(None)
    assert flt.should is None and len(flt.must) == 1


def test_tenant_filter_allows_public_or_own():
    tenant = uuid.uuid4()
    flt = tenant_filter(tenant)
    assert len(flt.should) == 2
    assert flt.should[1].match.value == str(tenant)


class FakeQdrant:
    def __init__(self, texts):
        self.texts = texts
        self.filters = []

    def query_points(self, name, **kwargs):
        self.filters.append(kwargs["query_filter"])
        for prefetch in kwargs["prefetch"]:
            self.filters.append(prefetch.filter)

        class P:
            def __init__(self, i, t):
                self.payload, self.score = {"text": t, "seq": i}, 1.0 / (i + 1)

        class R:
            points = [P(i, t) for i, t in enumerate(self.texts)]

        return R()


def reranker(scores=None, status=200):
    def handler(request):
        if status != 200:
            return httpx.Response(status)
        n = len(json.loads(request.content)["passages"])
        return httpx.Response(200, json={"scores": scores or list(range(n))})

    return httpx.Client(transport=httpx.MockTransport(handler), base_url="http://reranker")


def make(texts, http):
    return Retriever(FakeQdrant(texts), "c", http, embed=lambda q: ([0.0], ([1], [1.0])))


def test_every_branch_carries_the_tenant_filter():
    r = make(["a", "b"], reranker())
    tenant = uuid.uuid4()
    r.search("q", tenant_id=tenant)
    assert all(f == tenant_filter(tenant) for f in r.qdrant.filters)


def test_reranker_scores_reorder_results():
    r = make(["first", "second", "third"], reranker([0.1, 0.9, 0.5]))
    result = r.search("q", tenant_id=None, limit=2, rerank=True)
    assert [h["text"] for h in result.hits] == ["second", "third"]
    assert result.reranked is True


def test_falls_back_to_fused_order_when_reranker_is_down():
    r = make(["first", "second"], reranker(status=503))
    result = r.search("q", tenant_id=None, rerank=True)
    assert [h["text"] for h in result.hits] == ["first", "second"]
    assert result.reranked is False


def test_query_is_expanded_before_embedding():
    seen = []
    r = Retriever(
        FakeQdrant(["a"]), "c", reranker(), embed=lambda q: seen.append(q) or ([0.0], ([1], [1.0]))
    )
    r.search("HDFC GNPA", tenant_id=None, rerank=True)
    assert "gross NPA" in seen[0]


@pytest.mark.parametrize("query", ["", " ", "x" * 1001])
def test_rejects_empty_or_huge_queries(query):
    with pytest.raises(ValueError):
        make(["a"], reranker()).search(query, tenant_id=None)


def test_reranker_sees_expanded_query_and_heading():
    sent = []

    def handler(request):
        body = json.loads(request.content)
        sent.append(body)
        return httpx.Response(200, json={"scores": [0.0] * len(body["passages"])})

    http = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://reranker")
    qdrant = FakeQdrant(["1.11%"])
    r = Retriever(qdrant, "c", http, embed=lambda q: ([0.0], ([1], [1.0])))
    original = qdrant.query_points

    def with_heading(name, **kwargs):
        result = original(name, **kwargs)
        result.points[0].payload["heading"] = "Gross NPA and Net NPA"
        return result

    qdrant.query_points = with_heading
    r.search("HDFC GNPA", tenant_id=None, rerank=True)
    assert "gross NPA" in sent[0]["query"]
    assert sent[0]["passages"] == ["Gross NPA and Net NPA\n1.11%"]


def test_ties_are_broken_deterministically():
    class TiedQdrant(FakeQdrant):
        def query_points(self, name, **kwargs):
            result = super().query_points(name, **kwargs)
            for p, doc in zip(result.points, ["b", "a", "a"], strict=True):
                p.score, p.payload["doc_id"] = 0.5, doc
            result.points.reverse()
            return result

    r = Retriever(
        TiedQdrant(["x", "y", "z"]), "c", reranker(), embed=lambda q: ([0.0], ([1], [1.0]))
    )
    hits = r.search("q", tenant_id=None, rerank=False).hits
    assert [(h["doc_id"], h["seq"]) for h in hits] == [("a", 1), ("a", 2), ("b", 0)]


def test_company_scope_is_applied_to_every_branch():
    r = make(["a"], reranker())
    tenant = uuid.uuid4()
    r.search("q", tenant_id=tenant, isins={"INE040A01034"})
    for flt in r.qdrant.filters:
        assert flt == tenant_filter(tenant, {"INE040A01034"})
        assert flt.must[-1].key == "isin"
        assert flt.must[-1].match.any == ["INE040A01034"]
