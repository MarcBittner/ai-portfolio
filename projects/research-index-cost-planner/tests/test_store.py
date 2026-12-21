from rdplan import corpus, planner
from rdplan.metrics import Metrics, alerts, percentile
from rdplan.store import Filters, IndexUnavailable, Store, tokenize, validate


def make(n=1500):
    s = Store()
    s.ingest(corpus.generate(n))
    return s


def rec(i="a1", **kw):
    base = {"id": i, "kind": "paper", "year": 2020, "org": "X", "title": "Solid anode", "abstract": "lithium cell", "cites": 1}
    return {**base, **kw}


def test_validate_names_every_problem():
    _, p = validate({"id": "", "kind": "memo", "year": 3000, "org": "X", "title": "t", "abstract": "a", "cites": -1})
    assert len(p) == 4


def test_bad_records_are_quarantined_and_good_ones_kept():
    s = Store()
    r = s.ingest([rec("g"), rec("b", year="2020"), "junk"])
    assert (r["accepted"], r["quarantined"], len(s)) == (1, 2, 1)
    assert s.quarantine_count() == 2


def test_ingest_is_idempotent_and_reindexes_changed_text():
    s = Store()
    s.ingest([rec("a", abstract="lithium cell")])
    r = s.ingest([rec("a", abstract="graphene cell")])
    assert (r["accepted"], r["updated"], len(s)) == (0, 1, 1)
    assert "lithium" not in s.postings and "graphene" in s.postings


def test_hybrid_is_exact_and_post_filter_search_loses_hits():
    s = make()
    f = Filters(kind="patent", year_from=2025)
    terms = tokenize("lithium dendrite")
    exact = s.hybrid(terms, f, 10).ids
    assert exact
    assert all(d["kind"] == "patent" and d["year"] >= 2025 for d in s.fetch(exact))
    assert set(s.search(terms, f, 10).ids) < set(exact)


def test_hybrid_reads_fewer_postings_than_search_when_filter_is_tight():
    s = make()
    f = Filters(org="Solace Labs", year_from=2026, kind="patent")
    terms = tokenize("turbine")
    assert s.hybrid(terms, f, 10).detail["postings_read"] < s.search(terms, f, 10).detail["postings_read"]


def test_relational_cost_grows_with_rows_examined():
    s = make()
    wide = s.relational(tokenize("sensor"), Filters(), 10)
    narrow = s.relational(tokenize("sensor"), Filters(org="Solace Labs"), 10)
    assert wide.detail["rows_examined"] == len(s) > narrow.detail["rows_examined"]
    assert wide.units > narrow.units


def test_planner_picks_relational_without_words_and_hybrid_with_them():
    s = make()
    assert planner.choose(s, [], Filters(kind="paper"))[0] == "relational"
    assert planner.choose(s, ["sensor"], Filters(kind="paper"))[0] == "hybrid"


def test_index_outage_degrades_to_relational_and_says_so():
    s = make()
    s.search_up = False
    out = planner.plan_and_run(s, "lithium", Filters(), 5)
    assert out["strategy"] == "relational" and out["degraded"]
    try:
        s.hybrid(["x"], Filters(), 5)
    except IndexUnavailable:
        return
    raise AssertionError("expected IndexUnavailable")


def test_compare_marks_reference_recall():
    s = make()
    rows = {r["strategy"]: r for r in planner.compare(s, "lithium dendrite", Filters(kind="patent", year_from=2025), 10)["rows"]}
    assert rows["hybrid"]["recall_vs_exact_ranking"] == 1.0
    assert rows["search"]["recall_vs_exact_ranking"] < 1.0


def test_alerts_fire_on_outage_errors_slowness_and_quarantine():
    m = Metrics()
    for _ in range(6):
        m.record("/api/search", 400.0, False)
    m.fallback()
    names = " | ".join(a["name"] for a in alerts(m.snapshot(), 3, 100, False))
    for needle in ("search index down", "error rate", "p95 over budget", "degraded answers", "quarantined"):
        assert needle in names


def test_no_alerts_when_healthy():
    m = Metrics()
    for _ in range(10):
        m.record("/api/search", 5.0, True)
    assert alerts(m.snapshot(), 0, 100, True) == []


def test_percentile_edges():
    assert percentile([], 95) == 0.0
    assert percentile([1, 2, 3, 4, 100], 95) == 100
