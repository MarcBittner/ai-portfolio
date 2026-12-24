import json

from fastapi.testclient import TestClient

from clinicwh import insights, mapping, pipeline
from clinicwh.api import app

client = TestClient(app)
HARBOR = {"patient_id": "Chart #", "birth_date": "Born", "appt_at": "Slot", "booked_at": "Entered",
          "status": "Disp", "reminder_arm": "Txt Msg", "provider": "Seen By"}


def balance(summary):
    for r in summary["reconciliation"]:
        assert r["received"] == r["loaded"] + r["quarantined"] + r["superseded"], r
    return {r["source"]: r for r in summary["reconciliation"]}


def test_every_row_is_accounted_for_and_bad_rows_are_named():
    s = pipeline.summary()
    assert set(balance(s)) == {"north", "lakeside", "valley"}
    reasons = {q["problem"] for q in s["quarantine"]}
    assert {"No patient identifier", "Booking time cannot be read", "Birth date in the future",
            "Outcome code not recognised", "Appointment time cannot be read"} <= reasons


def test_late_file_corrects_outcomes_without_double_counting():
    before, after = pipeline.summary(), pipeline.summary(late=True)
    b, a = balance(before)["north"], balance(after)["north"]
    assert a["received"] == b["received"] + 43
    assert a["loaded"] == b["loaded"]
    assert after["no_shows"] == before["no_shows"] + 18


def test_names_never_reach_the_modelled_tables():
    con = pipeline.build()
    for table in ("fact_appointment", "dim_patient", "dim_provider", "stg"):
        columns = {r["column_name"] for r in pipeline.rows(con, f"DESCRIBE {table}")}
        assert not {c for c in columns if "name" in c}


def test_masked_samples_hold_no_patient_name():
    columns, data = mapping.profile()
    shown = json.dumps(mapping.masked_samples(columns, data))
    assert not any(row["Pt"] in shown or row["Chart #"] in shown for row in data[:4])


def test_value_rules_map_the_new_source_and_all_checks_pass():
    assert mapping.by_values() == HARBOR
    assert all(c["ok"] for c in mapping.check(HARBOR))


def test_swapped_dates_fail_the_check_and_do_not_load():
    wrong = {**HARBOR, "appt_at": "Entered", "booked_at": "Slot"}
    assert not next(c for c in mapping.check(wrong) if c["field"] == "booked_at")["ok"]
    assert client.post("/api/run", json={"mapping": wrong}).status_code == 409


def test_model_answer_is_tested_not_trusted():
    good = mapping.propose(chat=lambda *a: ("Here: " + json.dumps(HARBOR), "model"))
    assert good["source"] == "model" and all(c["ok"] for c in good["checks"])
    wrong = mapping.propose(chat=lambda *a: (json.dumps({**HARBOR, "status": "Pt", "provider": "Nope"}), "model"))
    assert {c["field"] for c in wrong["checks"] if not c["ok"]} == {"status", "provider"}
    junk = mapping.propose(chat=lambda *a: ("no idea", "model"))
    assert junk["source"].startswith("Value-profile") and junk["mapping"] == HARBOR


def test_approved_source_joins_the_warehouse():
    s = client.post("/api/run", json={"mapping": HARBOR}).json()
    assert balance(s)["harbor"]["loaded"] == 900


def test_reports_model_and_ab_readout():
    for name in pipeline.REPORTS:
        assert client.post(f"/api/report/{name}", json={}).json()["rows"]
    r = insights.insights()
    assert r["model"]["auc"] > 0.6 and r["model"]["top_decile_pct"] > r["model"]["base_rate_pct"]
    assert len(r["model"]["call_list"]) == 8
    assert r["ab"]["diff_points"] < 0 and r["ab"]["ci_low"] <= r["ab"]["diff_points"] <= r["ab"]["ci_high"]
    assert client.post("/api/report/nope", json={}).status_code == 404
    assert client.get("/health").json() == {"status": "ok"} and "warehouse" in client.get("/").text
