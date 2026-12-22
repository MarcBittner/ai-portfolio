from datetime import UTC, date, datetime, timedelta

from labdesk import ai, rules

R = {"lab_low": 15, "lab_high": 150, "clinic_low": 50, "clinic_high": 120, "critical_low": 5, "critical_high": None}
M = [{"marker": "Ferritin", "value": 22, "unit": "ng/mL", "level": "outside clinic range"}]


def test_levels():
    assert [rules.level(v, R) for v in (4, 10, 22, 80)] == [
        "critical", "outside lab range", "outside clinic range", "in range"]


def test_chart_match_needs_both_identifiers():
    patients = [{"id": 1, "mrn": "R-1", "dob": date(1990, 6, 2)}]
    assert rules.match("R-1", date(1990, 6, 2), patients) == 1
    assert rules.match("R-1", date(1990, 2, 6), patients) is None


def test_overdue_open_results_count_against_the_goal():
    now = datetime(2026, 1, 10, tzinfo=UTC)
    t = lambda h: now - timedelta(hours=h)
    rows = [{"arrived_at": t(100), "signed_at": t(90), "told_at": t(80)},
            {"arrived_at": t(70), "signed_at": None, "told_at": None}]
    assert rules.stats(rows, now)["within_percent"] == 50


def test_model_never_sees_identity():
    seen = []
    out = ai.draft("Maya", "Thyroid and iron", M,
                   chat=lambda s, p, v: (seen.append(p) or "Hi there, please book a visit about Ferritin.", "test"))
    assert "Maya" not in seen[0]
    assert out["text"].startswith("Hi Maya,") and out["source"] == "test"


def test_unsafe_drafts_fall_back_to_the_template():
    for bad in ("Hi there, all good.", "Hi there, Ferritin is low, start taking iron.",
                "Hi there, Ferritin should be 90."):
        out = ai.draft("Maya", "Thyroid and iron", M, chat=lambda *_, reply=bad: (reply, "test"))
        assert out["source"] == "Clinic template (no model)"
        assert "Ferritin" in out["text"]
