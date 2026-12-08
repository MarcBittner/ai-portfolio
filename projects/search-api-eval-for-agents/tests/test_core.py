import copy

from search_eval.agent import check_answer
from search_eval.backends import search
from search_eval.data import PROSPECTS
from search_eval.diagnose import diagnose
from search_eval.metrics import benchmark, ndcg, recall
from search_eval.poc import clean_config, extract_requirements, generate, validate


def test_ndcg_and_recall():
    gold = {"a": 2, "b": 1}
    assert ndcg(["a", "b"], gold) == 1.0
    assert ndcg(["x", "y"], gold) == 0.0
    assert recall(["a", "x", "y"], gold, 3) == 0.5


def test_requirements_come_from_notes():
    r = extract_requirements(PROSPECTS["scout"])
    assert r["monthly_queries"] == 2_000_000 and r["monthly_budget"] == 12500
    assert r["fresh_days"] == 90 and r["recall_floor"] == 0.8 and r["sources"]["monthly_budget"] == "N3"
    assert extract_requirements(PROSPECTS["devdocs"])["fresh_days"] == 420


def test_filters_apply():
    hits = search("keyword", "payment incident reporting deadline", {"include_domains": ["ledger-authority.example"]})
    assert hits and all(h["url"].startswith("https://ledger-authority.example") for h in hits)
    recent = search("keyword", "payment incident reporting deadline", {"start_published_date": "2026-01-01"})
    assert recent and all(h["published"] >= "2026-01-01" for h in recent)


def test_scout_picks_fresh_backend_and_is_ready():
    b = benchmark("scout")
    assert b["winner"] == "hybrid_fresh"
    rows = {r["backend"]: r for r in b["rows"]}
    assert rows["hybrid_fresh"]["ndcg"] - rows["serp_proxy"]["ndcg"] >= 0.2
    g = generate("scout")
    assert g["status"] == "ready" and g["handoff"] and "hybrid_fresh" in g["handoff"]


def test_blocked_candidate_is_never_the_pick():
    for pid in PROSPECTS:
        b = benchmark(pid)
        win = next(r for r in b["rows"] if r["backend"] == b["winner"])
        assert not win["blocked_by"]


def test_regwatch_is_blocked_and_diagnosed():
    g = generate("regwatch")
    assert g["status"] == "blocked" and g["handoff"] is None and g["validation"]["failing"]
    d = diagnose(PROSPECTS["regwatch"], g["config"])
    assert d["cause"] == "domain_typo" and "filings-registry.example" in d["detail"]
    assert d["fix"]["include_domains"][-1] == "filings-registry.example"
    assert validate(PROSPECTS["regwatch"], d["fix"])["ready"]


def test_diagnose_other_causes():
    p = PROSPECTS["devdocs"]
    base = clean_config("devdocs")
    assert diagnose(p, base)["cause"] == "healthy"
    assert diagnose(p, {**base, "start_published_date": "2026-11-15"})["cause"] == "date_window"
    assert diagnose(p, {**base, "include_domains": base["include_domains"][1:]})["cause"] == "domain_missing"
    assert diagnose(p, {**base, "backend": "serp_proxy"})["cause"] == "backend_weak"


def test_cost_budget_cause():
    p = copy.deepcopy(PROSPECTS["scout"])
    p["notes"][2]["text"] = p["notes"][2]["text"].replace("$12,500", "$9,000")
    cfg = clean_config("scout")
    assert any("monthly cost" in f for f in validate(p, cfg)["failing"])
    assert diagnose(p, cfg)["cause"] == "cost_budget"


def test_risks_cite_sources():
    g = generate("scout")
    assert g["risks"] and all(r["sources"] for r in g["risks"])
    assert any("N5" in r["sources"] for r in g["risks"])


def test_answer_grounding():
    src = [{"text": "The API allows 600 requests per minute."}]
    assert check_answer("It allows 600 requests per minute [1].", src)[0]
    assert not check_answer("It allows 900 requests per minute [1].", src)[0]
    assert not check_answer("It allows 600 requests per minute [2].", src)[0]
    assert not check_answer("It allows 600 requests per minute.", src)[0]
