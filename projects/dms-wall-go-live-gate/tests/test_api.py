import pytest
from fastapi.testclient import TestClient
from firm import firm

from wallgate.access import View
from wallgate.bundle import parse
from wallgate.gate import trace
from wallgate.main import MAX_BYTES, app, samples

client = TestClient(app, raise_server_exceptions=False)
LAUNCH = {s["id"]: s["files"] for s in samples()}


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def post(path, files, **more):
    return client.post(f"/api/{path}", json={"files": files, **more})


def numbers(r):
    return r["totals"]["breach"], r["totals"]["missing"]


def test_the_launch_sample_from_hold_to_go():
    files = LAUNCH["1-launch"]
    first = post("check", files).json()
    assert first["verdict"]["state"] == "hold" and numbers(first) == (36, 106)
    # The tempting repair: more documents arrive before the screen works.
    tempting = post("repair", files, fix="read_missing").json()["report"]
    assert tempting["totals"]["breach"] == 44 and tempting["totals"]["missing"] < 106
    for fix in ("expand_groups", "permission_sync", "fix_sso", "read_missing"):
        done = post("repair", files, fix=fix).json()
        files = done["files"]
        assert done["changes"]
    # What is left is the wall that shut out the service user.
    assert done["report"]["verdict"]["hold"] == ["WS-4560"]
    held = post("repair", files, fix="hold:WS-4560").json()["report"]
    assert held["verdict"]["state"] == "go"
    admitted = post("repair", files, fix="admit_service:WS-4560").json()["report"]
    assert admitted["verdict"]["state"] == "go"
    assert post("check", files, missing_pct=1).json()["verdict"]["state"] != "go"


@pytest.mark.parametrize("name", ["1-launch", "2-migration", "3-trial"])
def test_the_suggested_order_ends_in_go_and_never_adds_a_breach(name):
    files, r = LAUNCH[name], post("check", LAUNCH[name]).json()
    assert r["verdict"]["state"] == "hold"
    breach = r["totals"]["breach"]
    for step in r["plan"]:
        done = post("repair", files, fix=step["fix"]).json()
        files, now = done["files"], done["report"]["totals"]["breach"]
        assert now == step["breach"] <= breach
        breach = now
    assert done["report"]["verdict"]["state"] == "go" and done["report"]["plan"] == []


def test_the_reproduction_from_a_ticket_opens_in_the_app():
    t = post("ticket", LAUNCH["1-launch"], person="lferreira", doc="D-20411").json()
    assert t["rows_after"] < 20 < t["rows_before"]
    assert post("trace", t["files"], person=t["person"], doc=t["doc"]).json()["kind"] == "breach"
    assert all(w["in_scope"] for w in post("check", t["files"]).json()["workspaces"])


@pytest.mark.parametrize("person, doc, owner", [
    ("lferreira", "D-20411", "Implementation team"), ("pmehta", "D-20533", "Firm's DMS admin"),
    ("tokafor", "D-20560", "Firm's risk team"),
    ("nrowe", "D-20617", "Engineering, or the firm if the file has a password")])
def test_a_ticket_says_who_has_to_repair_the_fault(person, doc, owner):
    t = post("ticket", LAUNCH["1-launch"], person=person, doc=doc).json()
    assert t["owner"] == owner and f"Repair sits with: {owner}" in t["body"]


@pytest.mark.parametrize("name", LAUNCH)
def test_every_pair_can_be_traced_and_its_last_step_agrees_with_the_finding(name):
    b = parse(LAUNCH[name])
    v = View(b)
    for p in v.people:
        for d in v.documents:
            t = trace(b, p, d)
            assert t["steps"][-1]["ok"] == (t["kind"] == "ok"), (p, d)
            if t["kind"] != "ok":
                assert any(not s["ok"] for s in t["steps"][:-1]), (p, d)


def test_refusals():
    assert "users.csv is missing" in post("check", {}).json()["detail"]
    assert post("check", firm(), missing_pct=200).status_code == 422
    assert post("repair", firm(), fix="format_disk").status_code == 422
    assert post("repair", firm(), fix="hold:WS-404").status_code == 422
    assert post("trace", firm(), person="nobody", doc="D-1").status_code == 404
    assert post("ticket", firm(), person="ann", doc="D-1").status_code == 409
    assert post("ticket", firm(), person="ann", doc="D-404").status_code == 404
    assert client.post("/api/check", content=b"x" * (MAX_BYTES + 1)).status_code == 413


def test_too_many_pairs_are_refused_before_the_work_starts():
    f = firm()
    f["users.csv"] += "".join(f"x{i},x,,,active\n" for i in range(400))
    f["security.csv"] += "".join(f"D-9{i},document,WS-1,x,inherit,\n" for i in range(300))
    r = post("check", f)
    assert r.status_code == 422 and "too many" in r.json()["detail"]


def test_two_visitors_do_not_share_anything():
    a = post("repair", LAUNCH["1-launch"], fix="expand_groups").json()["report"]["totals"]
    assert post("check", LAUNCH["1-launch"]).json()["totals"]["breach"] == 36 != a["breach"]


def test_hostile_exports_get_an_answer_not_a_crash():
    chain = "".join(f"C{i},g:C{i + 1}\n" for i in range(3000)) + "C3000,u:cat\n"
    dense = "".join(f"L{i}-{a},g:L{i + 1}-{b}\n" for i in range(30) for a in range(3) for b in range(3))
    f = firm(groups=[("SCREEN,g:LATERALS\n", "SCREEN,g:L0-0\nSCREEN,g:C0\n" + dense + chain)])
    t = post("trace", f, person="cat", doc="D-1").json()
    assert t["kind"] == "ok" and t["steps"][1]["dms"].startswith("In SCREEN through C0")
    for bad in (firm(connector=[('"scope"', '"held_back": 5, "scope"')]), firm(sync=[("", "[" * 100_000)]),
                firm(sync=[("", '{"op":"list_documents","workspace":"WS-1","from":null,"status":[429]}')]),
                firm(users=[("ann,Ann", 'ann,"Ann')])):
        assert post("check", bad).status_code in (200, 422)
