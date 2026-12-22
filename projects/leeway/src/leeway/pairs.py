"""Near-identical earlier cases that the experts decided differently: the question worth asking them."""
import os

from llama_index.core import VectorStoreIndex
from llama_index.core.embeddings import BaseEmbedding
from llama_index.core.schema import QueryBundle, TextNode
from pydantic import PrivateAttr

from . import learn

MODEL = "BAAI/bge-small-en-v1.5"
CAP = int(os.environ.get("LEEWAY_PAIR_CAP", "800"))


class SmallEmbedding(BaseEmbedding):
    """A Hugging Face model run on CPU through ONNX."""
    _model: object = PrivateAttr()

    def __init__(self, cache_dir: str | None = None):
        super().__init__(model_name=MODEL)
        from fastembed import TextEmbedding

        self._model = TextEmbedding(MODEL, cache_dir=cache_dir, threads=2)

    def batch(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._model.embed(texts, batch_size=32)]

    def _get_text_embedding(self, text: str) -> list[float]:
        return self.batch([text])[0]

    def _get_text_embeddings(self, texts: list[str]) -> list[list[float]]:
        return self.batch(texts)

    def _get_query_embedding(self, query: str) -> list[float]:
        return self.batch([query])[0]

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return self._get_query_embedding(query)


def disagreements(train: list[dict], rule: dict, have, embed, limit: int = 4) -> list[dict]:
    """Start from denied cases the rule would have approved (any denied case if it has none) and
    find the closest approved case of the same type."""
    cases = [c for c in train if c["has_facts"]]
    cases = sorted(cases, key=lambda c: c["id"])[:CAP]
    denied = [c for c in cases if not c["approve"]]
    if not denied or len(denied) == len(cases):
        return []
    fooled = [c for c in denied if (t := have(c)) is not None and learn.approves(rule, t)]
    seeds = (fooled or denied)[:60]
    vectors = embed.batch([c["facts"][:2000] for c in cases])
    nodes = [TextNode(id_=c["id"], text=c["facts"][:2000], metadata={"approve": c["approve"]}, embedding=v,
                      excluded_embed_metadata_keys=["approve"]) for c, v in zip(cases, vectors, strict=True)]
    retriever = VectorStoreIndex(nodes, embed_model=embed).as_retriever(similarity_top_k=12)
    where = {c["id"]: i for i, c in enumerate(cases)}
    found = []
    for seed in seeds:
        hits = retriever.retrieve(QueryBundle(query_str=seed["facts"][:2000], embedding=vectors[where[seed["id"]]]))
        for h in hits:
            if h.node.metadata["approve"]:
                found.append({"denied": seed["id"], "approved": h.node.node_id, "similarity": round(float(h.score), 3),
                              "rule_would_approve_denied": seed in fooled})
                break
    found.sort(key=lambda p: -p["similarity"])
    out, used = [], set()
    for p in found:
        if p["denied"] not in used and p["approved"] not in used:
            used |= {p["denied"], p["approved"]}
            out.append(p)
    return out[:limit]
