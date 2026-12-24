"""Every expected number here was worked out by hand from the starting curve:
position 2 = 15%, 3 = 10%, 4 = 7.2%, 6 = 4.1%, 8 = 2.6%; AI answer citing others x0.55, citing us x0.80."""
import pytest

from rankdesk.curve import Curve
from rankdesk.export import Row, brand_pattern, norm_page
from rankdesk.models import Host, Request, Settings
from rankdesk.outcome import assess, delivery

L, S = "learn.x.example", "shop.x.example"
SETTINGS = Settings(hosts=[Host(host=L, visit_value=0.05), Host(host=S, visit_value=2, sells=True)], citation_value=4,
                    brand_terms=["acme"])
CURVE = Curve([])


def row(q, page, clicks, views, pos, ai="none", prev=None):
    return Row(q, page, clicks, views, pos, prev, {"ai_overview": ai, "chatgpt": "none", "perplexity": "none",
                                                   "gemini": "none"}, bool(brand_pattern(["acme"]).search(q)))


def run(rows, results=(), **kw):
    kw.setdefault("id", "R-1")
    kw.setdefault("title", "Work")
    return assess(Request(**kw), rows, SETTINGS, delivery(results), CURVE)


def test_title_gain_is_the_gap_to_the_normal_click_rate_without_brand():
    rows = [row("magnesium", f"{L}/a", 600, 10000, 2), row("acme magnesium", f"{L}/a", 100, 1000, 1)]
    out = run(rows, kind="title", pages=[f"https://{L}/a/"])
    assert [round(s["clicks"]) for s in out["steps"]] == [1080, 900, 900, 450]
    assert out["clicks"] == pytest.approx(450)
    assert out["value"] == pytest.approx(22.5)


def test_title_is_worth_little_when_the_ai_answer_took_the_clicks():
    out = run([row("insulin", f"{L}/a", 840, 10000, 2, "others")], kind="title", pages=[f"{L}/a"])
    assert out["status"] == "drop" and out["clicks"] == 0
    assert "AI answer" in out["reason"]


def test_refresh_moves_up_the_curve():
    out = run([row("vitamin d", f"{L}/a", 700, 10000, 4)], kind="refresh", pages=[f"{L}/a"], places=2)
    assert out["clicks"] == pytest.approx(390)


def test_citation_counts_clicks_and_answer_views():
    out = run([row("insulin", f"{L}/a", 1000, 20000, 3, "others")], kind="citation", pages=[f"{L}/a"])
    assert out["clicks"] == pytest.approx(150)
    assert out["views"] == pytest.approx(6000)
    assert out["value"] == pytest.approx(31.5)
    none = run([row("insulin", f"{L}/a", 1000, 20000, 3, "us")], kind="citation", pages=[f"{L}/a"])
    assert none["status"] == "drop"


def test_fix_returns_lost_clicks_at_the_shop_value():
    out = run([row("electrolytes", f"{S}/c", 100, 9000, 9, prev=900)], kind="fix", pages=[f"{S}/c"])
    assert out["clicks"] == pytest.approx(640) and out["value"] == pytest.approx(1280)
    blind = run([row("electrolytes", f"{S}/c", 100, 9000, 9)], kind="fix", pages=[f"{S}/c"])
    assert blind["status"] == "blocked" and "previous" in blind["reason"]


MERGE = [row("x", f"{L}/a", 200, 5000, 6), row("x", f"{L}/b", 100, 4000, 8), row("y", f"{L}/b", 50, 1000, 5)]


def test_merge_does_not_add_views_twice_and_charges_the_redirect():
    out = run(MERGE, kind="merge", pages=[f"{L}/a", f"{L}/b"], places=2)
    assert out["raw"] == pytest.approx(5000 * 0.072 - 300 - 0.15 * 50)
    assert out["overlap"] == pytest.approx(0.8)


def test_merge_of_pages_that_answer_different_questions_is_stopped():
    rows = [row("x", f"{L}/a", 200, 5000, 6), row("x", f"{L}/b", 1, 100, 8), row("y", f"{L}/b", 50, 1000, 5)]
    out = run(rows, kind="merge", pages=[f"{L}/a", f"{L}/b"])
    assert out["status"] == "blocked" and "9%" in out["reason"]


def test_new_page_starts_at_position_eight_unless_a_page_already_answers():
    new = {"kind": "new", "pages": [f"{L}/new"], "queries": ["berberine"], "searches": 10000}
    assert run([row("other", f"{L}/z", 1, 10, 9)], **new)["clicks"] == pytest.approx(78)
    out = run([row("berberine", f"{L}/old", 100, 4000, 7)], **new)
    assert out["status"] == "blocked" and out["existing"] == f"{L}/old"


def test_claims_come_first():
    rows = [row("berberine", f"{S}/b", 0, 10000, 2)]
    kw = {"kind": "title", "pages": [f"{S}/b"], "content": 1}
    bad = run(rows, wording="Berberine reverses diabetes", **kw)
    assert bad["status"] == "blocked" and bad["claims"]["level"] == "stop"
    ok = run(rows, wording="Berberine supports healthy metabolism", **kw)
    assert ok["status"] == "eligible" and ok["hours"]["claims"] == 2
    assert run(rows, wording="Berberine 500 mg capsules", **kw)["hours"]["claims"] == 0


def test_missing_pages_and_missing_data_say_so():
    assert "page" in run([row("x", f"{L}/a", 1, 10, 9)], kind="title")["reason"]
    assert "No search data" in run([row("x", f"{L}/a", 1, 10, 9)], kind="title", pages=[f"{L}/zzz"])["reason"]


def test_results_change_how_much_of_a_promise_is_believed():
    start = delivery([])["title"]
    weak = delivery([{"kind": "title", "expected": 600, "monthly": 0, "counts": True}])["title"]
    assert start == 0.5
    assert weak == pytest.approx(300 * 0.5 / 900)
    assert delivery([{"kind": "title", "expected": 600, "monthly": 0, "counts": False}])["title"] == 0.5
    assert delivery([{"kind": "title", "expected": 10, "monthly": -9000, "counts": True}])["title"] == 0


def test_page_addresses_are_compared_without_tracking():
    assert norm_page("HTTPS://WWW.Learn.X.example/A/?utm=1#top") == "learn.x.example/A"


def test_a_page_seen_only_by_people_who_type_the_brand_is_not_worth_work():
    out = run([row("acme", f"{L}/a", 100, 1000, 3)], kind="refresh", pages=[f"{L}/a"])
    assert out["status"] == "drop" and "our own name" in out["reason"]
