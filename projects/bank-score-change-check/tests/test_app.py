from fastapi.testclient import TestClient

from scorecheck.app import app
from scorecheck.data import applicants, features

client = TestClient(app)
BANK = ["low_days", "pay_swing", "since_pay", "prior_repaid"]


def gates(inputs):
    r = client.post("/api/check", json={"inputs": inputs}).json()
    return r, {g["name"].split()[0]: g["ok"] for g in r["gates"]}


def test_bank_inputs_pass_every_gate_and_release():
    r, ok = gates(BANK)
    assert r["passed"] and all(ok.values()), r["gates"]
    assert client.post("/api/release", json={"inputs": BANK}).status_code == 200


def test_future_data_ranks_better_but_is_held():
    r, ok = gates(BANK + ["overdraft_after"])
    assert ok == ok | {"Uses": False, "Ranks": True} and not r["passed"]
    assert client.post("/api/release", json={"inputs": BANK + ["overdraft_after"]}).status_code == 409


def test_area_index_fails_the_group_gate():
    r, ok = gates(BANK + ["area_index"])
    assert not ok["Treats"] and not r["passed"], r["gates"]


def test_no_change_does_not_pass():
    assert not gates([])[0]["passed"]


def test_inputs_known_on_the_request_day_ignore_later_days():
    a = applicants()[0]
    past = [row for row in a["feed"] if row[0] < 0]
    broken = past + [(d, 0.0, -100.0) for d in range(15)]
    full, cut = features(broken), features(a["feed"])
    assert {k: v for k, v in full.items() if k != "overdraft_after"} == {
        k: v for k, v in cut.items() if k != "overdraft_after"}


def test_every_decline_has_a_reason():
    for ident in client.get("/api/inputs").json()["samples"]:
        r = client.get(f"/api/applicant/{ident}", params={"inputs": ",".join(BANK)}).json()
        assert r["new"]["approved"] or r["new"]["reasons"]


def test_wrong_input_is_named():
    r = client.post("/api/check", json={"inputs": ["nope"]})
    assert r.status_code == 422 and r.json()["detail"].startswith("inputs:")
    assert client.get("/api/applicant/999999").status_code == 404
