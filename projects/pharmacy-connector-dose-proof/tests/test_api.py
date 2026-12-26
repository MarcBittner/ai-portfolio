import json
import subprocess
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

from doseproof import columns
from doseproof.main import app

c = TestClient(app)


def post(path, body, status=200):
    r = c.post(path, json=body)
    assert r.status_code == status, r.text
    return r.json()


def start(site):
    s = c.get(f"/api/sample/{site}").json()
    return s, post("/api/columns", {"past": s["past"], "sheets": s["sheets"]})


def proof(s, m, rules, answers=None, **more):
    return post("/api/prove", {"past": s["past"], "sheets": s["sheets"], "ingredients": s["ingredients"], "orders": m["orders"],
                               "worksheet": m["sheets"], "rules": rules, "answers": answers or {}, "tolerance": 3} | more)


def test_guided_path():
    s, m = start("one")
    assert not m["model"] and "word list" in m["by"] and m["private"] == ["PatientID"]
    p = proof(s, m, {})
    assert p["verdict"] == "stop" and p["wrong"] == 17
    p = proof(s, m, p["suggested"])
    assert p["verdict"] == "part" and len(p["questions"]) == 3
    r = post("/api/run", {"export": s["today"], "config": p["config"]})
    assert len(r["print"]) == 7 and len(r["held"]) == 6 and {h["rule"] for h in r["held"]} == {
        "amended", "basis:liothyronine", "basis:ketotifen", "strongest", "unreadable"}
    config = p["config"]
    for x in r["print"]:
        config["known"][x["rx"]] = [x["job"]["label_mg"], x["job"]["tablets"]]
    r = post("/api/run", {"export": s["after"], "config": config})
    assert len(r["known_changed"]) == 5
    assert r["stop"] and not r["print"] and r["proposal"]["reading"] == ["name_mg", "tablet", "tablets"]
    config |= {"reading": r["proposal"]["reading"], "standing": r["proposal"]["standing"]}
    r = post("/api/run", {"export": s["after"], "config": config})
    new = {x["rx"] for x in r["print"]}
    assert not r["stop"] and new and not new & {k for k, v in config["known"].items() if v}


def test_second_site_needs_one_answer():
    s, m = start("two")
    rules = proof(s, m, {})["suggested"]
    p = proof(s, m, rules)
    assert [q["id"] for q in p["questions"]] == ["site"]
    assert {o["label"] for o in p["questions"][0]["options"]} == {"60 x 5 mg", "120 x 2.5 mg"}
    held = post("/api/run", {"export": s["today"], "config": p["config"]})["held"]
    assert [h["rule"] for h in held] == ["reading", "reading"]
    pick = next(o for o in p["questions"][0]["options"] if o["label"] == "120 x 2.5 mg")["set"]
    p = proof(s, m, rules | {k: v for k, v in pick.items()}, pick)
    assert p["verdict"] == "go"
    jobs = post("/api/run", {"export": s["today"], "config": p["config"]})["print"]
    assert ("88327", 2.5, 120) in [(j["rx"], j["job"]["label_mg"], j["job"]["tablets"]) for j in jobs]


def test_downloaded_connector_decides_like_the_page_and_prints_once(tmp_path):
    s, m = start("one")
    config = proof(s, m, proof(s, m, {})["suggested"])["config"]
    r = c.post("/api/connector", json=config)
    assert r.headers["cache-control"] == "private, no-store" and "attachment" in r.headers["content-disposition"]
    (tmp_path / "connector.py").write_text(r.text)
    (tmp_path / "today.csv").write_text(s["today"])
    (tmp_path / "after.csv").write_text(s["after"])

    def go(name):
        return subprocess.run([sys.executable, "-I", "connector.py", name, "outbox"], cwd=tmp_path, capture_output=True, text=True,
                              check=False)
    page = post("/api/run", {"export": s["today"], "config": config})
    first = go("today.csv")
    assert first.returncode == 0, first.stderr
    jobs = {f.stem: json.loads(f.read_text()) for f in (tmp_path / "outbox").glob("*.json")}
    assert jobs == {x["rx"]: x["job"] for x in page["print"]}
    assert "0 to print, 6 held" in go("today.csv").stdout
    after = go("after.csv")
    assert after.returncode == 2 and after.stdout.startswith("STOP")
    assert len(list((tmp_path / "outbox").glob("*"))) == len(jobs)


def test_downloaded_connector_says_stop_instead_of_crashing(tmp_path):
    s, m = start("two")
    (tmp_path / "connector.py").write_text(c.post("/api/connector", json=proof(s, m, {})["config"]).text)
    (tmp_path / "today.csv").write_text(s["today"])
    (tmp_path / "outbox").mkdir()

    def go(name):
        r = subprocess.run([sys.executable, "-I", "connector.py", name, "outbox"], cwd=tmp_path, capture_output=True, text=True, check=False)
        return r.returncode, r.stdout[:5], r.stderr
    assert go("missing.csv") == (2, "STOP:", "")
    (tmp_path / "outbox" / "note.json").write_text('{"by": "someone else"}')
    assert go("today.csv") == (2, "STOP:", "")


def test_visitor_text_stays_text_in_the_connector():
    s, m = start("two")
    config = proof(s, m, {})["config"]
    config["ingredients"][0]["powder"] = "'''\nraise SystemExit(9)\n\"\"\""
    text = c.post("/api/connector", json=config).text
    assert "\nraise SystemExit(9)" not in text
    compile(text, "connector.py", "exec")


def test_api_answers_are_never_stored():
    assert c.get("/api/sample/one").headers["cache-control"] == "private, no-store"
    assert c.get("/health").json() == {"ok": True}


@pytest.mark.parametrize("change,status", [({"tolerance": 0}, 422), ({"tolerance": "x"}, 422), ({"past": ""}, 422),
                                           ({"answers": {"unit": "kg"}}, 422), ({"past": "x" * 500_000}, 422), ({"orders": {}}, 422),
                                           ({"past": "x" * 1_600_000}, 413), ({"ingredients": "a\nb"}, 422),
                                           ({"rules": {"unit": "kg"}}, 422)])
def test_bad_requests_get_a_sentence(change, status):
    s, m = start("one")
    r = c.post("/api/prove", json={"past": s["past"], "sheets": s["sheets"], "ingredients": s["ingredients"], "orders": m["orders"],
                                   "worksheet": m["sheets"], "rules": {}, "answers": {}, "tolerance": 3} | change)
    assert r.status_code == status and len(r.json()["error"]) > 15


def test_too_long_file_is_named():
    r = c.post("/api/columns", json={"past": "x" * 500_000, "sheets": "a,b"})
    assert r.json()["error"] == "The past orders are longer than 400,000 characters."


def test_wrong_column_is_not_ready():
    s, m = start("one")
    m["orders"]["strength"] = "DaysSupply"
    p = proof(s, m, {})
    assert p["verdict"] == "stop" and p["lost"] and not p["questions"]


def test_model_is_checked_and_sees_no_values(monkeypatch):
    seen = {}
    s = c.get("/api/sample/one").json()

    def model(heads):
        seen.update(heads)
        return {"orders": {"rx": "RxNo", "drug": "DrugDescription", "strength": "SigText", "unit": "Unit", "qty": "DaysSupply",
                           "sig": "SigText"}, "sheets": ["nonsense"]}, "test model"
    m = columns.match(s["past"], s["sheets"], model)
    assert m["model"] and m["orders"]["strength"] == "Strength"  # the proposed text column is no number, the word list steps in
    assert m["orders"]["qty"] == "DaysSupply"  # numbers pass this check; the powder then contradicts it
    assert len(m["refused"]) == 2
    assert "PatientID" not in seen["orders"] and seen["orders"]["DrugDescription"] == "AAAAAAAAAAAAAA AAA"


@pytest.mark.parametrize("reply", [httpx.ConnectError("down"), ValueError("no json"), "text"])
def test_model_gone(monkeypatch, reply):
    def model(_):
        if isinstance(reply, Exception):
            raise reply
        return reply, "x"
    s = c.get("/api/sample/one").json()
    m = columns.match(s["past"], s["sheets"], model)
    assert not m["model"] and m["orders"]["rx"] == "RxNo" and "did not give a usable answer" in m["by"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert not columns.match(s["past"], s["sheets"])["model"]
