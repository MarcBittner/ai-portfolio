from datetime import date, timedelta

from firmboard import ai, rules

TODAY = date(2026, 3, 1)


def task(title="Prepare return", hours=3, done=False, needs=False):
    return {"title": title, "estimate_hours": hours, "done": done, "needs_documents": needs}


def test_stage_waits_on_client_only_when_the_next_task_needs_the_documents():
    docs = [{"name": "W-2"}]
    assert rules.stage([task(needs=True)], docs) == "Waiting on client"
    assert rules.stage([task(needs=False)], docs) == "In progress"
    assert rules.stage([task("Partner review")], []) == "In review"
    assert rules.stage([task(done=True)], docs) == "Complete"


def test_risk_levels():
    assert rules.risk(TODAY - timedelta(1), TODAY, [task()], [])[0] == "overdue"
    assert rules.risk(TODAY + timedelta(5), TODAY, [task()], [{"name": "W-2"}])[0] == "at-risk"
    assert rules.risk(TODAY + timedelta(2), TODAY, [task(hours=9)], [])[0] == "at-risk"
    assert rules.risk(TODAY + timedelta(20), TODAY, [task()], [])[0] == "ok"


def test_model_draft_that_drops_a_document_is_replaced():
    good = ai.follow_up("Sam", "Tax", "March 6", ["W-2", "1099"], "Priya",
                        chat=lambda *a: ("Please upload your W-2 and 1099", "m"))
    assert good["source"] == "m"
    bad = ai.follow_up("Sam", "Tax", "March 6", ["W-2", "1099"], "Priya", chat=lambda *a: ("Please send W-2", "m"))
    assert bad["source"].startswith("Firm template") and "1099" in bad["text"] and "1099" in bad["checked"]


def test_model_failure_falls_back_to_the_template():
    def down(*a):
        raise OSError("down")

    out = ai.follow_up("Sam", "Tax", "March 6", ["W-2"], "Priya", chat=down)
    assert "- W-2" in out["text"] and out["checked"] == "Model unavailable"


def test_model_draft_that_reverses_the_request_is_replaced():
    out = ai.follow_up("Sam", "Tax", "March 6", ["W-2"], "Priya",
                       chat=lambda *a: ("Please find the attached W-2. I will send more.", "m"))
    assert out["checked"] == "Model draft claimed the documents were attached"
    assert out["source"].startswith("Firm template")
