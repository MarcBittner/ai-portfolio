from pathlib import Path

from fastapi.testclient import TestClient

from tieout import catalog, measures, note
from tieout.api import DB, app

ALL = set(measures.RULES)
client = TestClient(app)


def test_every_cent_of_the_gap_is_explained_under_every_rule_choice():
    keys = list(measures.RULES)
    for mask in range(2 ** len(keys)):
        rules = {k for i, k in enumerate(keys) if mask >> i & 1}
        assert measures.tie_out(DB, rules)["unexplained_cents"] == 0, rules


def test_naive_report_is_blocked_and_corrected_report_publishes():
    bad = measures.tie_out(DB, set(measures.DEFAULT_RULES))
    assert not bad["can_publish"]
    assert set(bad["model_faults"]) == {"duplicate", "month_edge", "test"}
    good = measures.tie_out(DB, ALL)
    assert good["can_publish"]
    assert [g["cause"] for g in good["groups"]] == ["no_order", "amount"]
    assert good["gap_cents"] == 380000 + 910000 + 90000 + 45000


def test_same_name_three_reports_three_numbers():
    assert len({r["bookings_cents"] for r in catalog.duplicate_reports(DB)}) == 3


def test_row_filter_passes_and_missing_filter_fails():
    for user in catalog.USERS:
        assert catalog.access_test(DB, user)["passed"]
    assert not catalog.access_test(DB, "east.manager", filtered=False)["passed"]


def test_note_rejects_invented_figures_and_falls_back(monkeypatch):
    t = measures.tie_out(DB, ALL)
    monkeypatch.setattr(note.llm, "chat", lambda *a, **k: {"text": "The gap is $5."})
    out = note.draft(t)
    assert out["source"] == "template" and "$5" in out["reason"]
    good = f"The difference is {note.money(t['gap_cents'])}, all timing."
    monkeypatch.setattr(note.llm, "chat", lambda *a, **k: {"text": good})
    assert note.draft(t)["source"] == "model"


def test_model_files_define_the_measure_the_app_shows():
    text = Path(__file__).parents[1].joinpath("model/definition/tables/fact_opportunity.tmdl").read_text()
    for key in ("closed_won", "dedupe"):
        assert measures.RULES[key][2] in text


def test_api():
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/api/tieout?rules=nope").status_code == 422
    assert client.get("/api/access?user=nobody").status_code == 422
    assert client.get("/api/dictionary").json()["collected_cents"] > 0
