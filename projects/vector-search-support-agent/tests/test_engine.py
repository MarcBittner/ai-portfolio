from vsearch_agent import customers as C
from vsearch_agent.engine import NORMALIZED_TOKENIZER, embed, latency, norm, stem, tokenize


def test_tokenizer_normalises_case_punctuation_plurals():
    assert tokenize("Resetting passwords,", NORMALIZED_TOKENIZER) == ["reset", "password"]
    raw = {"lowercase": False, "split": "whitespace", "stem": False}
    assert tokenize("Resetting passwords,", raw) == ["Resetting", "passwords,"]
    assert stem("alerts") == "alert"


def test_embedding_is_deterministic_and_unit_when_asked():
    assert embed("rotate token", True) == embed("rotate token", True)
    assert abs(norm(embed("rotate token", True)) - 1) < 1e-9
    assert norm(embed("rotate token " * 10, False)) > norm(embed("rotate token", False))


def test_latency_model_cold_costs_more_and_grows_with_payload():
    assert latency(4, 10, 500, True) > latency(4, 10, 500, False)
    assert latency(4, 500, 600_000, False) > latency(4, 10, 500, False)


def test_post_filter_loses_rows_pre_filter_keeps_them():
    cust = C.customer("post_filter_starvation", 0)
    idx = C.index_for(cust)
    q = cust["query"]
    post = idx.vector(q["text"], top_k=10, filters=q["filters"], nprobe=3, filter_mode="post")
    pre = idx.vector(q["text"], top_k=10, filters=q["filters"], nprobe=12, filter_mode="pre")
    assert len(post["ids"]) < 10 <= len(pre["ids"])
    assert all(idx.by_id[i]["attrs"]["tenant"] == "t07" for i in pre["ids"])


def test_exact_scan_covers_every_cluster():
    cust = C.customer("healthy", 0)
    idx = C.index_for(cust)
    r = idx.vector("rotate token", top_k=5, filters={}, nprobe=1, filter_mode="pre", exact=True)
    assert r["clusters_probed"] == idx.k and r["scanned"] == len(idx.docs)
