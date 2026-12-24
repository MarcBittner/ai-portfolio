import hashlib
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from postdrill.__main__ import main
from postdrill.main import app
from postdrill.report import Pause

web = TestClient(app)


def test_health():
    assert web.get("/health").json() == {"status": "ok"}


def test_every_example_has_a_replayed_trace_that_shows_the_failure(round1):
    r = web.post("/api/drill", json={"text": round1}).json()
    rolling = r["plans"]["rolling"]
    trace = r["traces"][rolling["examples"]["BN"]["once"]]
    assert trace["steps"][-1]["state"]["A"] == {"entries": 2, "balance": "$1,500.00", "announced": 1}
    assert "dies right after COMMIT, before ACK" in trace["story"]
    for plan in r["plans"].values():
        for reqs in plan["examples"].values():
            assert all(i in r["traces"] for i in reqs.values())


def test_sign_off_is_refused_for_the_plan_that_fails_and_given_for_the_one_that_holds(round2):
    no = web.post("/api/signoff", json={"text": round2, "plan": "rolling"})
    assert no.status_code == 409
    assert "posted once" in no.json()["detail"]["reasons"][0]
    yes = web.post("/api/signoff", json={"text": round2, "plan": "drain"})
    assert yes.status_code == 200
    assert yes.json()["orders_failed"] == 0 and yes.json()["pause"]["result"].startswith("10,800 deposits wait")


def test_sign_off_is_refused_when_the_pause_is_too_long(round2, safe):
    slow = {"arrivals": 1400, "capacity": 1500, "minutes": 12, "limit": 45}
    no = web.post("/api/signoff", json={"text": round2, "plan": "drain", "pause": slow})
    assert no.status_code == 409 and "180.0 minutes" in no.json()["detail"]["reasons"][0]
    assert web.post("/api/signoff", json={"text": safe, "plan": "rolling", "pause": slow}).status_code == 200


def test_fingerprint_is_the_one_sha256sum_gives(safe):
    r = web.post("/api/signoff", json={"text": safe, "plan": "rolling"}).json()
    assert r["sha256"] == hashlib.sha256(safe.encode()).hexdigest()


def test_one_changed_word_changes_the_fingerprint(safe):
    a = web.post("/api/signoff", json={"text": safe, "plan": "rolling"}).json()
    b = web.post("/api/signoff", json={"text": safe.replace("round 2", "round 3"), "plan": "rolling"}).json()
    assert a["sha256"] != b["sha256"]


def test_pause_arithmetic():
    # 12 min x 900 = 10,800 waiting; 600 spare a minute clears them in 18; 12 + 18 = 30.
    assert Pause(900, 1500, 12, 45).judge() | {"words": ""} == {
        "ok": True, "waiting": 10_800, "clear_minutes": 30.0, "words": ""}
    assert Pause(900, 1500, 12, 29).judge()["ok"] is False
    assert Pause(900, 900, 12, 45).judge()["clear_minutes"] is None


@pytest.mark.parametrize("body", [
    {"text": ""}, {"text": "DROP TABLE x"}, {"text": "x" * 30_000}, {}, {"text": 5},
])
def test_wrong_input_gets_a_sentence(body):
    r = web.post("/api/drill", json=body)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_nan_and_oversize():
    head = {"content-type": "application/json"}
    assert web.post("/api/pause", content='{"arrivals": NaN}', headers=head).status_code == 422
    assert web.post("/api/drill", json={"text": "x" * 200_000}).status_code == 413


def test_nothing_to_repair(safe):
    assert web.post("/api/repair", json={"text": safe}).status_code == 409


def test_visitors_at_once_get_their_own_answer(round1, safe):
    texts = [t + "\n-- mine\n" for t in (round1, safe)] * 2  # more than run at once
    with ThreadPoolExecutor(4) as pool:
        got = [r.json()["failed"] for r in pool.map(lambda t: web.post("/api/drill", json={"text": t}), texts)]
    assert got[:2] == got[2:] and got[0] > 100 and got[1] == 0


def test_command_line_gate(tmp_path, round2, capsys):
    f = tmp_path / "release.sql"
    f.write_text(round2)
    assert main([str(f), "--plan", "drain"]) == 0
    assert main([str(f), "--plan", "rolling"]) == 1
    assert "HOLD" in capsys.readouterr().out
    f.write_text("nonsense")
    assert main([str(f)]) == 2
