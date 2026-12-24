import pytest
from fastapi.testclient import TestClient

from hrsync.main import app

web = TestClient(app)


@pytest.fixture
def case():
    s = web.get("/api/sample").json()
    return {"hr": s["hr"], "directory": s["directory"], "day": s["day"], "rules": {"match": "number_email", "unknown": "suspend"},
            "decisions": []}


def test_guided_path_over_http(case):
    findings = web.post("/api/check", json=case).json()["findings"]
    assert web.post("/api/run", json=case).status_code == 422
    case["decisions"] = [{"kind": "hold", "target": f["target"]} for f in findings]
    r = web.post("/api/run", json=case | {"stop_after": 4}).json()
    assert r["status"] == "stopped"
    r = web.post("/api/resume", json={"directory": r["directory"], "day": case["day"], "steps": r["steps"]}).json()
    assert r["status"] == "done"
    nightly = {"directory": r["directory"], "day": "2026-12-08"}
    hr = web.post("/api/tomorrow", json=nightly | {"yesterday": case["hr"], "kind": "short"}).json()["hr"]
    n = web.post("/api/night", json=case | nightly | {"hr": hr, "yesterday": case["hr"], "brake": 3}).json()
    assert n["status"] == "stopped" and n["steps"] == []


def test_record_is_never_cached_and_never_a_formula(case):
    case["directory"] += "=cmd@x.example,=1+1,,,active,2026-12-06,,,,\n"
    r = web.post("/api/record", json=case)
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
    assert ",'=1+1," in r.text and ",=1+1," not in r.text


def test_wrong_input_is_named_not_thrown(case):
    for change, word in (({"hr": ""}, "HR export"), ({"directory": "a,b\n1,2\n"}, "Directory export"), ({"day": "soon"}, "date"),
                         ({"day": ""}, "date"), ({"hr": "\0\0\0"}, "HR export")):
        r = web.post("/api/check", json=case | change)
        assert r.status_code == 422 and word in r.json()["error"]
    assert web.post("/api/check", json=case | {"hr": "x" * 4_100_000}).status_code == 413
    assert web.post("/api/check", json=case | {"hr": "x" * 2_100_000}).json() == {"error": "HR export: larger than 2 MB"}
    assert web.post("/api/check", json=case | {"day": None}).json() == {"error": "Run date: this value does not fit"}


def test_ticket_answer_without_a_model_says_rules(case, monkeypatch):
    q = case | {"target": "jorge.castillo@fernhill.example", "tickets": web.get("/api/sample").json()["tickets"]}
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert web.post("/api/tickets", json=q).json()["source"] == "rules"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = web.post("/api/tickets", json=q).json()
    assert r["source"] == "rules" and r["dropped"]


def test_five_thousand_people_are_checked(case):
    hr = "Employee ID,First Name,Last Name,Work Email,Worker Status,Start Date,Department\n" + "".join(
        f"{i},Ann{i},Lee{i},a{i}@x.example,Active,2020-01-01,Ops\n" for i in range(5000))
    d = "Email,First Name,Last Name,State\n" + "".join(f"a{i}@x.example,Ann{i},Lee{i},active\n" for i in range(5000))
    r = web.post("/api/check", json=case | {"hr": hr, "directory": d}).json()
    assert r["counts"]["wrong"] == 0 and len(r["changes"]) == 5000
