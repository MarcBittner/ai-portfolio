import csv
import io

import pytest
from fastapi.testclient import TestClient

from editrescue.main import app

c = TestClient(app)
KEY = ["company", "po_number", "po_line"]


def ask(name, **more):
    s = c.get(f"/api/sample/{name}").json()
    late = s.pop("late")
    if more.pop("since", False):
        more["late"] = late
    r = c.post("/api/plan", json=s | more)
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
    return r.json()


def test_guided_path():
    p = ask("number")
    assert p["verdict"] == "stop" and p["totals"]["today"]["wrong"] == 22 and p["totals"]["merge"]["wrong"] == 29
    assert p["search"]["best"]["columns"] == KEY and "files" not in p
    assert ask("number", columns=["po_number", "po_line"])["verdict"] == "stop"
    assert ask("number", columns=KEY)["verdict"] == "decide"
    wins = {"promised_date": "column", "priority": "edit"}
    p = ask("number", columns=KEY, wins=wins, since=True)
    assert p["verdict"] == "ready" and p["late"] == 2
    assert sum(p["totals"]["fates"].values()) == p["totals"]["edits"] == 32
    rows = list(csv.DictReader(io.StringIO(p["files"]["edits_to_apply.csv"])))
    assert len(rows) == p["totals"]["fates"]["move"] == 26
    assert len({(r["key"], r["property"]) for r in rows}) == 26
    assert [r["value"] for r in rows if r["key"] == "1000|4500158|10" and r["property"] == "note"] == ["air freight cancelled"]
    assert 'OWN_CHANGE_TIME = ["promised_date"]' in p["files"]["transform.py"]


def test_both_old_keys_lead_to_the_same_plan():
    """The two samples hold the same work under two different bad keys, so the rescued edits must be the same."""
    wins = {"promised_date": "column", "priority": "edit"}
    a, b = (ask(n, columns=KEY, wins=wins, since=True)["files"]["edits_to_apply.csv"] for n in ("number", "hash"))
    assert a == b


def test_a_key_with_a_date_loses_the_edits_on_the_lines_that_moved():
    p = ask("hash")
    assert p["totals"]["merge"] == {"wrong": 0, "lost": 6, "right": 23, "gone": 1, "unplaced": 0}


def test_names_from_a_file_stay_text_in_the_transform():
    evil = 'x"]\nraise SystemExit(9)\n#'
    head = f'build,k,"{evil.replace(chr(34), chr(34) * 2)}",v\n'
    builds = head + "2026-03-01,1,a,pump\n2026-03-01,2,b,shaft\n2026-03-02,1,b,shaft\n2026-03-02,2,a,pump\n"
    edits = "edit_id,edited_at,edited_by,key,property,value\ne1,2026-03-01T10:00,p,1,note,x\n"
    r = c.post("/api/plan", json={"builds": builds, "edits": edits, "old_key": "k", "columns": [evil]}).json()
    assert r["verdict"] == "ready"
    assert "\nraise" not in r["files"]["transform.py"]
    compile(r["files"]["transform.py"], "transform.py", "exec")


@pytest.mark.parametrize("change,status", [
    ({"builds": ""}, 422), ({"old_key": "nope"}, 422), ({"columns": ["nope"]}, 422), ({"columns": ["company", "company"]}, 422),
    ({"wins": {"priority": "me"}}, 422), ({"builds": "x" * 800_000}, 422), ({"builds": "x" * 1_600_000}, 413), ({"edits": 5}, 422)])
def test_bad_requests_get_a_sentence(change, status):
    s = c.get("/api/sample/number").json()
    r = c.post("/api/plan", json=s | change)
    assert r.status_code == status and len(r.json()["error"]) > 15


def test_health_and_unknown_address():
    assert c.get("/health").json() == {"ok": True}
    assert c.get("/api/none").status_code == 404
