from screendesk import facts, rules

CLEAN = {"ref": "T-1", "licence_class": "A", "years_licensed": 5, "failed_drug_test": False,
         "events": [], "jobs": [(60, 0)]}


def decide(**change):
    return rules.decide({**CLEAN, **change}, rules.DEFAULTS)


def test_outcomes():
    assert decide()["outcome"] == "clear"
    assert decide(events=[("speeding", 3), ("speeding", 8)])["outcome"] == "review"
    assert decide(events=[("preventable_crash", 3), ("preventable_crash", 9)])["outcome"] == "decline"
    assert decide(years_licensed=1)["outcome"] == "decline"
    assert decide(failed_drug_test=True)["outcome"] == "decline"


def test_old_events_weigh_less_then_nothing():
    assert decide(events=[("speeding", 12)])["score"] == 88
    assert decide(events=[("speeding", 13)])["score"] == 94
    assert decide(events=[("speeding", 37)])["score"] == 100


def test_gap_between_jobs_costs_points():
    assert decide(jobs=[(60, 20), (14, 0)])["score"] == 90
    assert decide(jobs=[(60, 20), (17, 0)])["score"] == 100


def test_changing_a_rule_moves_applications(api):
    same = api.post("/api/screen", {}, format="json").json()
    strict = api.post("/api/screen", {"min_years": 6}, format="json").json()
    assert same["moved"] == 0 and strict["moved"] > 0
    assert strict["counts"]["decline"] > same["counts"]["decline"]
    assert sum(strict["counts"].values()) == 60


def test_wrong_rule_is_named(api):
    for body, field in [({"min_years": 99}, "min_years"), ({"nope": 1}, "nope"),
                        ({"clear_score": 40, "review_score": 60}, "review_score")]:
        r = api.post("/api/screen", body, format="json")
        assert r.status_code == 400 and field in r.json()


def test_prefetch_and_cache_cut_queries():
    slow, fast, cached = facts.measure()
    assert (slow["queries"], fast["queries"], cached["queries"]) == (121, 3, 0)
    assert facts.load_one_by_one() == facts.load_prefetched()


def test_page_and_one_application(api):
    assert b"Screening" in api.get("/").content
    assert api.get("/health").json() == {"ok": True}
    assert api.get("/api/applicants/A-001").json()["ref"] == "A-001"
    assert api.get("/api/applicants/zz").status_code == 404
    assert api.get("/settings.py").status_code == 404
