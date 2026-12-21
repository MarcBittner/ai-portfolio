from orchestrator import knowledge as k


def test_hybrid_ranks_the_matching_runbook_first():
    assert k.INDEX.search("name lookups time out across unrelated services", k=1)[0]["id"] == "RB-08"


def test_service_boost_only_breaks_ties_near_the_top():
    plain = k.INDEX.search("replica behind", k=3)
    boosted = k.INDEX.search("replica behind", "reporting-db", k=3)
    assert plain[0]["id"] == boosted[0]["id"] == "RB-09"


def test_blast_radius_follows_dependents_transitively():
    assert k.blast_radius("cart-db") == ["batch-runner", "checkout-api", "ingress", "web-frontend"]
    assert k.blast_radius("web-frontend") == ["ingress"]


def test_modes_differ():
    q = "one core pinned every hour"
    assert k.INDEX.search(q, mode="bm25")[0]["bm25"] > 0
    assert k.INDEX.search(q, mode="vector")[0]["vector"] > 0
