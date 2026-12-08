"""Cross-encoder reranker on the local GPU: POST /rerank {query, passages} -> {scores}.
Runs as a local process bound to 127.0.0.1 (see README); it holds no data and no secrets."""

from typing import Any, Protocol

from fastapi import FastAPI
from pydantic import BaseModel, Field

MODEL = "BAAI/bge-reranker-base"
MAX_PASSAGES = 100


class Scorer(Protocol):
    def predict(self, pairs: list[tuple[str, str]], **kwargs: Any) -> Any: ...


class RerankRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    passages: list[str] = Field(max_length=MAX_PASSAGES)

    model_config = {"extra": "forbid"}

    def model_post_init(self, _context: Any) -> None:
        if any(len(p) > 20000 for p in self.passages):
            raise ValueError("passage too long")


class RerankResponse(BaseModel):
    scores: list[float]


def load_model() -> Scorer:
    import torch
    from sentence_transformers import CrossEncoder

    device = "cuda" if torch.cuda.is_available() else "cpu"
    return CrossEncoder(MODEL, device=device, max_length=512)


def create_app(model: Scorer | None = None) -> FastAPI:
    app = FastAPI(title="RetailEdge reranker")
    state: dict[str, Scorer] = {}

    def scorer() -> Scorer:
        if "model" not in state:
            state["model"] = model or load_model()
        return state["model"]

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "model": MODEL}

    @app.post("/rerank")
    def rerank(request: RerankRequest) -> RerankResponse:
        if not request.passages:
            return RerankResponse(scores=[])
        pairs = [(request.query, p) for p in request.passages]
        return RerankResponse(scores=[float(s) for s in scorer().predict(pairs, batch_size=32)])

    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(create_app(load_model()), host="127.0.0.1", port=8002)  # load before serving
