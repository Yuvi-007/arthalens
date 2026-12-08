"""Gold retrieval index: chunk rows in Postgres plus a Qdrant collection with a dense vector
(bge-small-en-v1.5, quantised ONNX via fastembed, so the API can embed queries without
PyTorch) and a BM25 sparse vector, fused with Reciprocal Rank Fusion. Every search is
filtered by tenant."""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache
from typing import Any

import psycopg
from fastembed import SparseTextEmbedding, TextEmbedding
from qdrant_client import QdrantClient, models

from retailedge_pipelines.chunking import Chunk
from retailedge_pipelines.settings import PipelineSettings

DENSE_MODEL = "BAAI/bge-small-en-v1.5"
SPARSE_MODEL = "Qdrant/bm25"
_NAMESPACE = uuid.UUID("6f1f5c2e-6d0b-4d8e-9d3c-5a6b7c8d9e0f")


@dataclass(frozen=True)
class IndexedDocument:
    sha256: str
    document_id: int
    isin: str
    doc_type: str
    s3_key: str
    tenant_id: uuid.UUID | None


@cache
def _dense() -> TextEmbedding:
    return TextEmbedding(DENSE_MODEL)


@cache
def _sparse() -> SparseTextEmbedding:
    return SparseTextEmbedding(SPARSE_MODEL)


def qdrant_client(settings: PipelineSettings) -> QdrantClient:
    key = settings.qdrant_api_key.get_secret_value() or None
    return QdrantClient(
        url=settings.qdrant_url, api_key=key, https=settings.qdrant_url.startswith("https")
    )


def point_id(sha256: str, seq: int) -> str:
    return str(uuid.uuid5(_NAMESPACE, f"{sha256}:{seq}"))


def citation(hit: dict[str, Any]) -> str:
    """[doc_id:page:bbox]; doc_id is the first 16 hex digits of the file's SHA-256."""
    return f"[{hit['doc_id'][:16]}:{hit['page']}:{','.join(hit['bbox'])}]"


def ensure_collection(client: QdrantClient, name: str) -> None:
    if not client.collection_exists(name):
        client.create_collection(
            name,
            vectors_config={
                "dense": models.VectorParams(size=384, distance=models.Distance.COSINE)
            },
            sparse_vectors_config={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
        )
    for field in ("tenant_id", "isin", "doc_type", "doc_id"):
        client.create_payload_index(name, field, models.PayloadSchemaType.KEYWORD)


def _embedding_text(chunk: Chunk) -> str:
    parts = [chunk.heading or "", f"{chunk.speaker}: " if chunk.speaker else ""]
    return f"{parts[0]}\n{parts[1]}{chunk.text}".strip()


def index_chunks(
    client: QdrantClient, name: str, doc: IndexedDocument, chunks: Iterable[Chunk]
) -> int:
    # Points are keyed by (sha256, seq), so anything already indexed is skipped, not re-embedded.
    chunks = list(chunks)
    existing = (
        {
            str(p.id)
            for p in client.retrieve(
                name, [point_id(doc.sha256, c.seq) for c in chunks], with_payload=False
            )
        }
        if chunks
        else set()
    )
    chunks = [c for c in chunks if point_id(doc.sha256, c.seq) not in existing]
    if not chunks:
        return 0
    texts = [_embedding_text(c) for c in chunks]
    dense = list(_dense().embed(texts))
    sparse = list(_sparse().embed(texts))
    points = [
        models.PointStruct(
            id=point_id(doc.sha256, c.seq),
            vector={
                "dense": d.tolist(),
                "bm25": models.SparseVector(indices=s.indices.tolist(), values=s.values.tolist()),
            },
            payload={
                "tenant_id": str(doc.tenant_id) if doc.tenant_id else None,
                "doc_id": doc.sha256,
                "document_id": doc.document_id,
                "isin": doc.isin,
                "doc_type": doc.doc_type,
                "s3_key": doc.s3_key,
                "seq": c.seq,
                "page": c.page,
                "bbox": [f"{v:.2f}" for v in (c.x0, c.y0, c.x1, c.y1)],
                "kind": c.kind,
                "heading": c.heading,
                "speaker": c.speaker,
                "speaker_role": c.speaker_role,
                "text": c.text,
            },
        )
        for c, d, s in zip(chunks, dense, sparse, strict=True)
    ]
    client.upsert(name, points, wait=True)
    return len(points)


def _tenant_filter(tenant_id: uuid.UUID | None) -> models.Filter:
    public = models.IsNullCondition(is_null=models.PayloadField(key="tenant_id"))
    if tenant_id is None:
        return models.Filter(must=[public])
    own = models.FieldCondition(key="tenant_id", match=models.MatchValue(value=str(tenant_id)))
    return models.Filter(should=[public, own])


def search(
    client: QdrantClient, name: str, query: str, tenant_id: uuid.UUID | None, limit: int = 5
) -> list[dict[str, Any]]:
    """Hybrid dense + BM25 search fused with RRF. The tenant filter is applied to every
    branch, so private chunks can never be fused into another tenant's results."""
    flt = _tenant_filter(tenant_id)
    dense = next(iter(_dense().query_embed(query)))
    sparse = next(iter(_sparse().query_embed(query)))
    result = client.query_points(
        name,
        prefetch=[
            models.Prefetch(query=dense.tolist(), using="dense", limit=limit * 4, filter=flt),
            models.Prefetch(
                query=models.SparseVector(
                    indices=sparse.indices.tolist(), values=sparse.values.tolist()
                ),
                using="bm25",
                limit=limit * 4,
                filter=flt,
            ),
        ],
        query=models.FusionQuery(fusion=models.Fusion.RRF),
        query_filter=flt,
        limit=limit,
        with_payload=True,
    )
    return [dict(point.payload or {}, score=point.score) for point in result.points]


def write_chunks(conn: psycopg.Connection, document_id: int, chunks: Iterable[Chunk]) -> int:
    inserted = 0
    with conn.transaction():
        for c in chunks:
            inserted += conn.execute(
                """INSERT INTO chunks (document_id, seq, page, x0, y0, x1, y1, content)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                   ON CONFLICT (document_id, seq) DO NOTHING""",
                (document_id, c.seq, c.page, c.x0, c.y0, c.x1, c.y1, c.text),
            ).rowcount
    return inserted
