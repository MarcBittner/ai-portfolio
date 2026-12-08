from typing import Literal

from pydantic import BaseModel, Field, model_validator

from ragbench.bench import Config

Chunker = Literal["fixed", "sentence", "recursive"]
Embedder = Literal["hash", "hashchar", "ollama", "openrouter"]
Retrieval = Literal["dense", "bm25", "hybrid"]
Reranker = Literal["none", "lexical", "llm"]
Provider = Literal["auto", "free", "paid", "offline", "ollama", "anthropic",
                   "openrouter", "openai", "mock"]
SortKey = Literal["mrr", "ndcg_at_10", "hit_at_1", "hit_at_5", "context_precision",
                  "answer_f1"]


class ConfigIn(BaseModel):
    chunker: Chunker = "recursive"
    chunk_size: int = Field(40, ge=8, le=200)
    overlap: int = Field(8, ge=0, le=100)
    embedder: Embedder = "hash"
    retrieval: Retrieval = "hybrid"
    reranker: Reranker = "none"
    k: int = Field(3, ge=1, le=10)

    @model_validator(mode="after")
    def _overlap_lt_size(self):
        if self.overlap >= self.chunk_size:
            raise ValueError("overlap must be smaller than chunk_size")
        return self

    def to_config(self) -> Config:
        return Config(self.chunker, self.chunk_size, self.overlap, self.embedder,
                      self.retrieval, self.reranker, self.k)


class RunRequest(BaseModel):
    config: ConfigIn = ConfigIn()
    seed: int = Field(0, ge=0, le=2**31)
    use_llm: bool = False
    provider: Provider = "auto"
    detail: bool = True


class SweepRequest(BaseModel):
    chunkers: list[Chunker] = Field(["fixed", "recursive"], min_length=1, max_length=3)
    sizes: list[int] = Field([16, 32], min_length=1, max_length=6)
    overlaps: list[int] = Field([0], min_length=1, max_length=4)
    embedders: list[Embedder] = Field(["hash"], min_length=1, max_length=4)
    retrievals: list[Retrieval] = Field(["dense", "bm25", "hybrid"], min_length=1,
                                        max_length=3)
    rerankers: list[Reranker] = Field(["none", "lexical"], min_length=1, max_length=3)
    k: int = Field(3, ge=1, le=10)
    seed: int = Field(0, ge=0, le=2**31)
    sort_by: SortKey = "mrr"
    use_llm: bool = False
    provider: Provider = "auto"

    @model_validator(mode="after")
    def _bounds(self):
        if any(s < 8 or s > 200 for s in self.sizes):
            raise ValueError("sizes must be between 8 and 200")
        if any(o < 0 or o > 100 for o in self.overlaps):
            raise ValueError("overlaps must be between 0 and 100")
        return self


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    config: ConfigIn = ConfigIn()
    seed: int = Field(0, ge=0, le=2**31)
    top: int = Field(5, ge=1, le=15)
