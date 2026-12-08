import json
from pathlib import Path

import pytest

from ragbench import bench
from ragbench.bench import Config, expand_grid, run_config, sweep
from ragbench.chunking import chunk_corpus
from ragbench.corpus import Doc, doc_by_id, docs, queries
from ragbench.embed import cosine, hash_embed
from ragbench.prebake import build
from ragbench.retrieval import build_index, retrieve


def test_corpus_shape_and_gold_integrity():
    assert len(docs()) == 60
    assert 40 <= len(queries()) <= 45
    ids = doc_by_id()
    assert len(ids) == 60
    for q in queries():
        assert q.gold and all(g in ids for g in q.gold)
    blob = " ".join(d.text for d in docs()) + " ".join(q.text for q in queries())
    assert "@" not in blob and "http" not in blob


@pytest.mark.parametrize("chunker", ["fixed", "sentence", "recursive"])
def test_chunkers_cover_every_doc_and_respect_size(chunker):
    chunks = chunk_corpus(docs(), chunker, 16, 0)
    assert {c.doc_id for c in chunks} == {d.id for d in docs()}
    assert all(len(c.text.split()) <= 16 or chunker == "sentence" for c in chunks)
    assert len(chunks) >= len(docs())


def test_fixed_chunker_overlap_exact():
    d = Doc("x", "T", " ".join(f"w{i}" for i in range(20)))
    chunks = chunk_corpus([d], "fixed", 10, 4)
    words = [c.text.split() for c in chunks]
    assert words[0][-4:] == words[1][:4]
    assert words[0][0] == "T."


def test_hash_embedding_is_unit_and_deterministic():
    a, b = hash_embed("ferry bicycle fee"), hash_embed("ferry bicycle fee")
    assert a == b
    assert cosine(a, b) == pytest.approx(1.0)
    assert hash_embed("ferry bicycle fee", seed=1) != a
    assert cosine(a, hash_embed("quarterly firmware rollback")) < 0.5


def test_bm25_ranks_exact_term_first():
    chunks = chunk_corpus(docs(), "recursive", 40, 0)
    idx = build_index(chunks, "hash", 0)
    hits = retrieve(idx, "parasitic wasps whitefly", "bm25", 3)
    assert idx.chunks[hits[0][0]].doc_id == "d18"


def test_hybrid_is_rrf_of_both_rankings():
    chunks = chunk_corpus(docs(), "recursive", 40, 0)
    idx = build_index(chunks, "hash", 0)
    hits = retrieve(idx, "what is the ferry bicycle fee", "hybrid", 5)
    assert hits == sorted(hits, key=lambda h: -h[1])
    assert hits[0][1] <= 2 / 61 + 1e-9


def test_run_config_metrics_in_range_and_deterministic():
    cfg = Config("recursive", 32, 0, "hash", "bm25", "none", 3)
    a, b = run_config(cfg), run_config(cfg)
    assert a["metrics"] == b["metrics"]
    assert a["cost"]["context_tokens"] == b["cost"]["context_tokens"]
    for v in a["metrics"].values():
        assert 0.0 <= v <= 1.0
    assert a["judge"]["mode"] == "offline" and a["judge"]["faithfulness"] is None
    assert a["cost"]["est_usd"] == 0.0
    assert a["latency"]["query_ms"] > 0


def test_sweep_determinism_with_fixed_seed():
    g = bench.DEFAULT_GRID
    cfgs = expand_grid(g["chunkers"], g["sizes"], g["overlaps"], g["embedders"],
                       g["retrievals"], g["rerankers"], g["k"])

    def strip(board):
        return [(r["key"], r["rank"], r["metrics"]) for r in board]

    assert len(cfgs) == 24
    assert strip(sweep(cfgs, seed=7)) == strip(sweep(cfgs, seed=7))


def test_bm25_beats_dense_offline():
    dense = run_config(Config("recursive", 32, 0, "hash", "dense", "none", 3))
    bm25 = run_config(Config("recursive", 32, 0, "hash", "bm25", "none", 3))
    assert bm25["metrics"]["mrr"] > dense["metrics"]["mrr"]


def test_unavailable_real_embedder_falls_back_to_hash(monkeypatch):
    from ragbench import llm
    monkeypatch.setattr(llm, "reachable", lambda timeout=1.5: False)
    monkeypatch.setattr(llm, "OPENROUTER_API_KEY", None)
    r = run_config(Config("recursive", 32, 0, "ollama", "dense", "none", 3))
    assert r["embedder_used"] == "hash"


def test_llm_reranker_falls_back_to_lexical_offline(monkeypatch):
    from ragbench import llm
    monkeypatch.setattr(llm, "complete_json",
                        lambda *a, **k: (None, llm.LLMResult("", "mock", "mock")))
    r = run_config(Config("recursive", 32, 0, "hash", "bm25", "llm", 3))
    assert r["reranker_used"] == "lexical"


def test_sweep_cap_enforced():
    cfgs = expand_grid(["fixed", "sentence", "recursive"], [16, 32], [0], ["hash"],
                       ["dense", "bm25", "hybrid"], ["none", "lexical"], 3)
    assert len(cfgs) == 36
    with pytest.raises(ValueError):
        sweep(cfgs)


def test_overlap_not_below_size_is_dropped():
    assert expand_grid(["fixed"], [10], [10, 12], ["hash"], ["bm25"], ["none"], 3) == []


def test_committed_findings_match_the_current_sweep():
    committed = json.loads((Path(bench.__file__).parent / "data" / "findings.json")
                           .read_text())
    assert committed == build()
