"""Hybrid retrieval for the API: glossary expansion -> dense + BM25 (fastembed ONNX, no
PyTorch) fused with RRF in Qdrant -> optional GPU rerank. Every branch is tenant-filtered.
Embedding models must match /pipelines (retailedge_pipelines.index)."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import Any

import httpx
from qdrant_client import QdrantClient, models

from retailedge_api.config import Settings
from retailedge_api.engine.glossary import expand_query

DENSE_MODEL = "BAAI/bge-small-en-v1.5"
SPARSE_MODEL = "Qdrant/bm25"
Embedder = Callable[[str], tuple[list[float], tuple[list[int], list[float]]]]


@dataclass(frozen=True)
class SearchResult:
    hits: list[dict[str, Any]]
    reranked: bool
    expanded_query: str


def tenant_filter(tenant_id: uuid.UUID | None, isins: set[str] | None = None) -> models.Filter:
    """Public or own-tenant points, optionally limited to the companies a question names."""
    public = models.IsNullCondition(is_null=models.PayloadField(key="tenant_id"))
    company: list[models.Condition] = (
        [models.FieldCondition(key="isin", match=models.MatchAny(any=sorted(isins)))]
        if isins
        else []
    )
    if tenant_id is None:
        return models.Filter(must=[public, *company])
    own = models.FieldCondition(key="tenant_id", match=models.MatchValue(value=str(tenant_id)))
    return models.Filter(should=[public, own], must=company or None)


@cache
def _models() -> tuple[Any, Any]:
    from fastembed import SparseTextEmbedding, TextEmbedding

    return TextEmbedding(DENSE_MODEL), SparseTextEmbedding(SPARSE_MODEL)


def fastembed_query(text: str) -> tuple[list[float], tuple[list[int], list[float]]]:
    dense_model, sparse_model = _models()
    dense = next(iter(dense_model.query_embed(text)))
    sparse = next(iter(sparse_model.query_embed(text)))
    return dense.tolist(), (sparse.indices.tolist(), sparse.values.tolist())


def _passage(hit: dict[str, Any]) -> str:
    heading = hit.get("heading")
    return f"{heading}\n{hit['text']}" if heading else str(hit["text"])


class Retriever:
    def __init__(
        self, qdrant: Any, collection: str, http: httpx.Client, embed: Embedder = fastembed_query
    ) -> None:
        self.qdrant, self.collection, self.http, self.embed = qdrant, collection, http, embed

    @classmethod
    def from_settings(cls, settings: Settings) -> "Retriever":
        key = settings.qdrant_api_key.get_secret_value() or None
        qdrant = QdrantClient(
            url=settings.qdrant_url, api_key=key, https=settings.qdrant_url.startswith("https")
        )
        return cls(qdrant, settings.qdrant_collection, httpx.Client(base_url=settings.reranker_url))

    def search(
        self,
        query: str,
        tenant_id: uuid.UUID | None,
        limit: int = 5,
        rerank: bool = False,
        expand: bool = True,
        isins: set[str] | None = None,
    ) -> SearchResult:
        if not query.strip() or len(query) > 1000:
            raise ValueError("query must be 1-1000 characters")
        text = expand_query(query) if expand else query
        dense, (indices, values) = self.embed(text)
        flt = tenant_filter(tenant_id, isins)
        pool = limit * 4 if rerank else limit
        result = self.qdrant.query_points(
            self.collection,
            prefetch=[
                models.Prefetch(query=dense, using="dense", limit=pool * 2, filter=flt),
                models.Prefetch(
                    query=models.SparseVector(indices=indices, values=values),
                    using="bm25",
                    limit=pool * 2,
                    filter=flt,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            query_filter=flt,
            limit=pool,
            with_payload=True,
        )
        hits = [dict(p.payload or {}, score=p.score) for p in result.points]
        # RRF produces many exact ties; break them by document and position so the same query
        # always returns the same order.
        hits.sort(key=lambda h: (-h["score"], str(h.get("doc_id", "")), h.get("seq", 0)))
        reranked = False
        if rerank and hits:
            try:
                # Same text the dense model indexed (heading + body), and the expanded query:
                # the cross-encoder does not know Indian banking abbreviations.
                response = self.http.post(
                    "/rerank",
                    json={"query": text, "passages": [_passage(h) for h in hits]},
                    timeout=10.0,
                )
                response.raise_for_status()
                scores = response.json()["scores"]
                if len(scores) == len(hits):
                    for hit, score in zip(hits, scores, strict=True):
                        hit["rerank_score"] = score
                    hits.sort(key=lambda h: h["rerank_score"], reverse=True)
                    reranked = True
            except (httpx.HTTPError, KeyError, ValueError):
                reranked = False  # degrade to fused order; callers see reranked=False
        return SearchResult(hits[:limit], reranked, text)
