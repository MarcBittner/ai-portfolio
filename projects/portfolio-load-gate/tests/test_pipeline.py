from fastapi.testclient import TestClient

from loadgate.api import app
from loadgate.pipeline import run, trace


def decide(result, reason="checked against the source"):
    out = {}
    for i in result["exceptions"]:
        if i["severity"] == "blocking" and i["actions"] and i["decision"] is None:
            action = "keep first" if "keep first" in i["actions"] else i["actions"][0]
            out[i["id"]] = {"action": action, "reason": reason, "by": "tester"}
    return out


def test_renamed_column_holds_the_file_until_mapped():
    held = run()
    assert not held["published"]
    assert [i["ref"] for i in held["exceptions"] if i["rule"] == "missing column"] == ["rate_usd_kwh"]
    mapped = run(mapping=True)
    assert not [i for i in mapped["exceptions"] if i["rule"] == "missing column"]


def test_planted_faults_are_found():
    rules = {(i["feed"], i["rule"]) for i in run(mapping=True)["exceptions"]}
    assert rules == {
        ("sites", "exact duplicate"), ("contracts", "unknown site"), ("meter", "conflicting duplicate"),
        ("meter", "impossible output"), ("meter", "missing month"), ("invoices", "amount not rate x kWh"),
        ("invoices", "billed differs from meter"), ("invoices", "differs from control sheet"),
    }


def test_publish_only_when_every_blocking_exception_is_decided():
    decisions = decide(run(mapping=True))
    assert len(decisions) >= 6
    for skipped in decisions:
        partial = {k: v for k, v in decisions.items() if k != skipped}
        assert not run(partial, mapping=True)["published"], skipped
    final = run(decisions, mapping=True)
    assert final["published"] and final["open"] == 0 and len(final["rows"]) == 18
    assert all(r["month"] for r in final["rows"])


def test_a_wrong_reading_or_a_held_file_raises_no_false_alarm():
    refs = [i["ref"] for i in run(mapping=True)["exceptions"] if i["rule"] == "billed differs from meter"]
    assert refs == ["INV-1005 2026-10"]
    assert not [i for i in run()["exceptions"] if i["rule"] == "unknown contract"]


def test_every_received_row_is_loaded_held_or_a_duplicate():
    for result in (run(), run(mapping=True), run(decide(run(mapping=True)), mapping=True)):
        for r in result["reconciliation"]:
            assert r["loaded_rows"] + r["held_rows"] + r["duplicate_rows"] == r["file_rows"], r["feed"]
            if r["feed"] in ("meter", "invoices"):
                parts = r["loaded_total"] + r["held_total"] + r["duplicate_total"]
                if result["exceptions"] and r["balances"]:
                    assert round(parts, 2) == round(r["sent_total"] - r["total_gap"], 2), r["feed"]


def test_choosing_the_other_duplicate_changes_the_loaded_reading():
    base = run(mapping=True)
    issue = next(i for i in base["exceptions"] if i["rule"] == "conflicting duplicate")

    def reading(action):
        r = run({issue["id"]: {"action": action, "reason": "meter photo", "by": "tester"}}, mapping=True)
        return next(x["kwh"] for x in r["rows"] if (x["site_id"], x["month"]) == ("S01", "2026-10"))

    assert reading("keep first") - reading("use this row") == 3100
    other = run({issue["id"]: {"action": "use this row", "reason": "meter photo", "by": "tester"}}, mapping=True)
    assert "INV-1001 2026-10" in [i["ref"] for i in other["exceptions"] if i["rule"] == "billed differs from meter"]


def test_roles_see_only_their_columns():
    ops = run(mapping=True, role="operations")["rows"]
    fin = run(mapping=True, role="finance")["rows"]
    assert all("amount_usd" not in r and r["customer_name"] == "masked" for r in ops)
    assert any("invented" in (r["customer_name"] or "") for r in fin)


def test_trace_names_the_file_lines_behind_a_number():
    t = trace("S01", "2026-10", mapping=True)
    assert [s["file"] for s in t["sources"]].count("meter.csv") == 2
    assert all(s["raw"] for s in t["sources"])


def test_api_refuses_a_decision_without_reason_or_for_nothing():
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    bad = {"decisions": {"meter:2:type": {"action": "exclude", "reason": "", "by": "me"}}}
    assert c.post("/api/run", json=bad).status_code == 422
    unknown = {"decisions": {"meter:999:type": {"action": "exclude", "reason": "because", "by": "me"}}}
    assert c.post("/api/run", json=unknown).status_code == 422
    wrong = {"mapping": True, "decisions": {"contracts:8:unknown site": {"action": "accept", "reason": "because", "by": "me"}}}
    assert c.post("/api/run", json=wrong).status_code == 422
