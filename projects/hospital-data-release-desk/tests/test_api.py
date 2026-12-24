from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from small import workspace

from releasedesk import desk
from releasedesk.main import app

client = TestClient(app)


def sample(slug):
    return next(s for s in client.get("/api/samples").json() if s["id"] == slug)


def post(path, ws, status=200, **more):
    got = client.post(f"/api/{path}", json={"workspace": ws, **more})
    assert got.status_code == status, got.text[:400]
    return got.json()


def test_guided_path_hold_change_stop_recover_release():
    ws = sample("lakemoor")["workspace"]
    first = post("check", ws)
    assert first["state"] == "hold"
    assert {f["id"] for f in first["findings"] if f["state"] == "open"} == {"retention", "local_copies"}
    assert "+" in first["terraform_diff"]
    post("release", ws, 409)
    ws |= post("terraform", ws)
    assert post("check", ws)["state"] == "ready"
    stopped = post("release", ws, 409)
    assert stopped["status"] == "stopped" and len(stopped["survivors"]) == 2
    decisions = {s["note"]: "quarantine" for s in stopped["survivors"]}
    out = post("release", ws, decisions=decisions)
    masked = post("release", ws, decisions=dict.fromkeys(decisions, "mask"))
    # Each stopped note held the only ECOG score of an eligible patient.
    assert (masked["count"]["eligible"], out["count"]["eligible"]) == (64, 62)
    assert out["record"]["rows"]["notes"]["cleared"] == masked["record"]["rows"]["notes"]["cleared"] - 2


def test_deidentified_hospital_after_the_side_letter():
    ws = sample("tamsin-valley")["workspace"]
    first = post("check", ws)
    assert first["choices"]["dates"] == "offsets" and first["best"]["enough"]
    year = next(o for o in first["options"]["dates"] if o["id"] == "year")
    assert (year["days"], first["best"]["days"], first["best"]["eligible"]) == (2, 5, 47)
    assert (year["eligible"], year["unknown"]) == (0, 139)
    ws |= post("sign", ws, finding="dates", choices=first["choices"])
    ws |= post("terraform", ws)
    assert post("release", ws)["status"] == "released"


def test_hospital_that_must_send_again_and_amend():
    given = sample("orrery-county")
    ws = given["workspace"]
    assert {f["id"] for f in post("check", ws)["findings"] if f["state"] == "open"} == {
        "transfer", "columns", "note_permission"}
    ws["files"] |= given["resent"]["files"]
    ws["manifest"] = given["resent"]["manifest"]
    after = post("check", ws)
    assert after["best"]["enough"] and after["best"]["days"] == 30
    ws |= post("sign", ws, finding="note_permission")
    assert post("release", ws)["status"] == "released"


def test_wrong_input_is_a_plain_422():
    ws = workspace()
    for bad in ({"terms": "x: [1"}, {"files": {"patients": "a\x00b"}}, {"terraform": "{{"}):
        error = post("check", ws | bad, 422)
        assert error["where"] and error["message"]
    post("check", ws, 422, study={"icd_prefix": "C34'; DROP TABLE patients"})
    post("check", ws, 422, lead={"legal_days": -1})
    post("release", ws, 422, decisions={"n1": "ignore"})
    post("sign", ws, 422, finding="dates")
    raw = client.post("/api/check", content=b'{"workspace": "\\ud800"}', headers={"content-type": "application/json"})
    assert raw.status_code == 422
    assert client.post("/api/check", content=b"x" * 3_000_001).status_code == 413


def test_two_visitors_do_not_see_each_other():
    ours, theirs = workspace(), sample("tamsin-valley")["workspace"]
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda i: post("check", [ours, theirs][i % 2], study={"min_patients": 1}), range(8)))
    assert len({r["fingerprint"] for r in got}) == 2
    assert all(r == got[i % 2] for i, r in enumerate(got))


@pytest.mark.parametrize("path", ["/health", "/api/samples"])
def test_reads(path):
    assert client.get(path).status_code == 200


def test_the_prepared_sample_answer_is_the_worked_out_one():
    ws = sample("tamsin-valley")["workspace"]
    study = {"icd_prefix": "C34", "age_min": 18, "age_max": 75, "treatment_days": 42, "lab_min": 9, "ecog_max": 1,
             "min_patients": 40}
    assert post("check", ws, study=study) == desk.check(ws, {}, study, {})
    assert post("check", ws, study=study | {"age_max": 60}) == desk.check(ws, {}, study | {"age_max": 60}, {})
    assert post("check", ws, lead={"legal_days": 2})["best"]["days"] == 2


def test_errors_are_named_in_the_readers_words():
    ws = workspace()
    long = post("check", ws | {"agreement": "y" * 60_001}, 422)
    assert (long["where"], long["message"]) == ("agreement.md", "is too long; this demo stops at 60000 characters")
    assert post("check", ws | {"files": ws["files"] | {"notes": "y" * 1_000_001}}, 422)["where"] == "notes.csv"
    assert "oldest age" in post("check", ws, 422, study={"age_max": 9999})["message"]
