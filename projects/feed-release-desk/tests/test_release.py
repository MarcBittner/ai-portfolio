from fastapi.testclient import TestClient

from feedrelease.api import app
from feedrelease.samples import samples

c = TestClient(app)
S = samples()


def load(key, **contract):
    s = S[key]
    return {"csv": s["csv"], "contract": {"expected_rows": s["expected_rows"], "expected_total": s["expected_total"], **contract}}


def publish(body, digest, **extra):
    return c.post("/api/publish", json={**body, "approver": "Sam Lee", "reviewed_digest": digest, **extra})


def test_clean_file_is_released_once_with_a_handoff():
    body = load("clean")
    r = c.post("/api/run", json=body).json()
    assert r["passed"] and len(r["quarantine"]) == 1
    assert r["silver"]["rows"] + len(r["quarantine"]) == r["bronze"]["rows"] == 60
    assert round(sum(g["billed"] for g in r["gold"]), 2) == r["silver"]["total"]
    out = publish(body, r["digest"], asks=["Add dental claims <b>"])
    assert out.status_code == 200
    book = out.json()["runbook"]
    assert "Approved by: Sam Lee" in book and "Add dental claims (b)" in book and "missing id" in book
    again = publish(body, r["digest"], released=[out.json()["release_id"]])
    assert again.status_code == 409 and "already released" in again.json()["detail"]


def test_bad_and_cut_off_files_cannot_be_released():
    bad = c.post("/api/run", json=load("bad")).json()
    assert not bad["passed"]
    assert {"duplicate claim id", "amount out of range", "unknown status", "missing id", "amount is not a number",
            "service date after the file date", "service date too old"} == set(bad["reason_counts"])
    assert publish(load("bad"), bad["digest"]).status_code == 409
    short = c.post("/api/run", json=load("short")).json()
    assert [x["name"] for x in short["checks"] if not x["ok"]] == ["Matches the sender's control totals"]
    assert publish(load("short"), short["digest"]).status_code == 409


def test_review_is_void_when_rules_change_and_approver_is_required():
    digest = c.post("/api/run", json=load("clean")).json()["digest"]
    changed = publish(load("clean", max_quarantine_pct=50), digest)
    assert changed.status_code == 409 and "changed after you reviewed" in changed.json()["detail"]
    r = c.post("/api/publish", json={**load("clean"), "approver": "  ", "reviewed_digest": digest})
    assert r.status_code == 409


def test_schema_change_holds_the_whole_file():
    r = c.post("/api/run", json=load("renamed"))
    assert r.status_code == 422 and "member_id" in r.json()["detail"]


def test_odd_input_is_refused_or_quarantined():
    head = "claim_id,member_id,provider_id,service_date,amount,status\n"
    r = c.post("/api/run", json={"csv": head + "C1,M1\nC2,M2,P1,nope,1e9,paid\n"}).json()
    assert [q["reasons"][0] for q in r["quarantine"]] == ["wrong number of fields", "amount is not a number"]
    assert not r["passed"]
    assert c.post("/api/run", json={"csv": ""}).status_code == 422
    assert c.post("/api/run", json={"csv": head + '"x'}).status_code == 422
    assert c.post("/api/run", json={"csv": head + "a\n" * 2001}).status_code == 422


def test_databricks_sql_follows_the_rules():
    on = c.post("/api/run", json=load("clean")).json()["databricks_sql"]
    off = c.post("/api/run", json=load("clean", known_status=False, unique_claim=False)).json()["databricks_sql"]
    assert "CONSTRAINT known_status" in on and "QUALIFY" in on
    assert "known_status" not in off and "QUALIFY" not in off
