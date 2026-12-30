from fastapi.testclient import TestClient

from wavegate.api import app

client = TestClient(app)


def ask(**state):
    return client.post("/api/assess", json=state).json()


def test_a_slip_on_the_critical_path_moves_the_pilot_and_float_absorbs_one_off_it():
    base = ask()
    assert base["verdict"] == "NO-GO" and base["late"] > 0 and "pos" in base["path"] and "feed" not in base["path"]
    assert ask(slips={"e2e": 5})["late"] == base["late"] + 5
    assert ask(slips={"forecast": 5})["late"] == base["late"]


def test_recovery_saves_exactly_what_it_says_and_nothing_off_the_path():
    base = ask()
    for option in base["options"]:
        assert base["late"] - ask(applied=[option["id"]])["late"] == option["saves"], option["id"]
    assert next(o for o in base["options"] if o["id"] == "extra_data")["saves"] == 0


def test_a_vendor_commitment_does_not_move_with_the_plan():
    committed = [v["committed"] for v in ask()["vendors"]]
    changed = ask(slips={"design": 10}, applied=["split_pos"])["vendors"]
    assert [v["committed"] for v in changed] == committed


def test_go_needs_every_gate():
    done = dict(applied=["overlap_training", "second_shift", "split_pos"], closed=["D-101", "D-107"],
                signed=["operations", "finance", "support"])
    assert ask(**done)["verdict"] == "GO"
    for key, fewer in (("applied", []), ("closed", ["D-101"]), ("signed", ["operations", "finance"])):
        assert ask(**{**done, key: fewer})["verdict"] == "NO-GO", key


def test_report_and_csv_follow_the_state():
    assert "D-107" in ask()["report"]
    assert "D-107" not in ask(closed=["D-107"])["report"]
    rows = client.post("/api/plan.csv", json={"slips": {"api": 30}}).text.splitlines()
    assert len(rows) == 11 and rows[3].endswith(",30,yes")


def test_bad_input_names_the_field():
    for body, field in (({"slips": {"nope": 1}}, "slips"), ({"slips": {"api": -1}}, "slips"),
                        ({"closed": ["D-999"]}, "closed")):
        response = client.post("/api/assess", json=body)
        assert response.status_code == 422 and response.json()["detail"].startswith(field)
    assert client.get("/health").json() == {"ok": True}
