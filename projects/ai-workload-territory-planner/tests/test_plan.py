from territoryplan import ai, needs, plan
from territoryplan.db import Store


def test_target_list_is_ranked_and_tiered():
    accounts = plan.targets(Store())
    scores = [a["score"] for a in accounts]
    assert scores == sorted(scores, reverse=True)
    assert accounts[0]["tier"] == "A" and accounts[-1]["tier"] == "C"


def test_quarter_coverage_counts_only_this_quarter():
    q = plan.quarter(Store())
    assert q["won"] == 63900
    assert q["open"] == 192200 + 141800 + 97200 + 127400
    assert q["gap"] == 420000 - 63900
    assert q["new_pipeline_needed"] == 3 * q["gap"] - q["open"]


def test_plays_follow_account_signals():
    top = plan.plays_for(Store(), "meridian")[0]
    assert top["fit"] == 100 and top["id"] in {"documents", "assistant"}


def test_sizing_scales_with_volume():
    db = Store()
    docs, forecast = (db.rows("SELECT * FROM plays WHERE id = ?", i)[0] for i in ("documents", "forecasting"))
    assert plan.size(docs, 40000, 3.0)["credits_per_month"] == 1740
    assert plan.size(forecast, 100000, 3.0)["credits_per_month"] == 3600


def test_large_deal_needs_the_field_cto():
    opp = {k: 1 for k in plan.CHECKS} | {"field_cto": 0, "annual_value": 190000}
    assert plan.missing_for(opp, 3) == ["Field CTO briefed"]
    assert plan.missing_for(opp | {"annual_value": 90000}, 3) == []


def test_notes_are_quoted_and_blockers_ranked_first():
    data = needs.roadmap(Store())
    blocked = [t["blocked_pipeline"] for t in data["themes"]]
    assert blocked == sorted(blocked, reverse=True)
    assert data["themes"][0]["theme"] == "Accuracy, evaluation and trust"
    assert needs.classify("Lunch was nice.") == {"sentence": "Lunch was nice.", "categories": [], "blocking": False}


def draft(text):
    return ai.executive_brief("Priya", "Meridian Mutual", "Document extraction", "Read claims.", "$62,600",
                              "95% on 500 documents.", chat=lambda *_: (text, "test model"))


def test_model_draft_is_used_only_when_it_passes_the_checks():
    good = "Priya, for Meridian Mutual the estimate is $62,600 a year, proven at 95%. Can we meet for 30 minutes on your volumes?"
    assert draft(good)["source"] == "test model"
    assert draft(good + "\n\nBest regards,\n[Your Name]")["text"] == good
    for bad in (good.replace("$62,600", "$60,000"), good + " You also save $5,000.", good + " 40% faster.",
                good + " We guarantee it.",
                good + " [Your Name]",
                good.replace("your volumes", "it"), "Meridian Mutual proposes this. " + good):
        out = draft(bad)
        assert out["source"] == "Standard template (no model)", bad
        assert "$62,600" in out["text"]


def test_seeded_deal_values_match_the_calculator():
    db = Store()
    plays = {p["id"]: p for p in db.rows("SELECT * FROM plays")}
    for o in db.rows("SELECT * FROM opportunities"):
        assert o["annual_value"] == plan.size(plays[o["play_id"]], o["units"], 3.0)["annual_value"], o["account_id"]
