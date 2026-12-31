from fastapi.testclient import TestClient

from takeover import core
from takeover.api import app
from takeover.data import DECLARED, LIVE, SERVERS

client = TestClient(app)


def server(name, **kw):
    return {"name": name, "os": "Ubuntu 22.04", "role": "linux-app", "depends": [], "restore_days": 10,
            "cert_days": None, "patch_days": 5, "admin_open": False, "documented": True, "rollback": True,
            "in_azure": False, **kw}


def test_a_server_moves_after_what_it_depends_on():
    p = core.plan([server("web", depends=["app"]), server("app", depends=["db"]), server("db", role="sql")])
    assert [w["servers"] for w in p["waves"]] == [["db"], ["app"], ["web"]]


def test_dependency_loop_and_unknown_name_stop_the_cutover():
    p = core.plan([server("a", depends=["b"]), server("b", depends=["a"]), server("c", depends=["ghost"])])
    by = {n: w for w in p["waves"] for n in w["servers"]}
    assert not by["a"]["go"] and "loop" in " ".join(by["a"]["blockers"])
    assert not by["c"]["go"] and "ghost" in " ".join(by["c"]["blockers"])


def test_gate_opens_only_with_recent_restore_rollback_and_certificate():
    for bad in ({"restore_days": None}, {"restore_days": 91}, {"rollback": False}, {"cert_days": 29}):
        assert not core.plan([server("x", **bad)])["waves"][0]["go"], bad
    assert core.plan([server("x", restore_days=90, cert_days=30)])["waves"][0]["go"]


def test_wave_waits_for_an_earlier_blocked_wave():
    p = core.plan([server("app", depends=["db"]), server("db", restore_days=None)])
    assert not p["waves"][1]["go"] and "wave 1" in " ".join(p["waves"][1]["blockers"])


def test_riskiest_first_with_reasons():
    r = core.plan([server("ok"), server("old", os="Windows Server 2012 R2", admin_open=True)])["risks"]
    assert r[0]["name"] == "old" and r[0]["score"] > r[1]["score"] == 0 and len(r[0]["reasons"]) == 2


def test_import_blocks_only_for_what_is_already_in_azure():
    t = core.terraform([server("a-1", in_azure=True), server("b")])
    assert "azurerm_linux_virtual_machine.a_1" in t and "virtualMachines/a-1" in t and "virtualMachines/b" not in t
    assert 'backend "azurerm"' in t


def test_drift_reports_changed_missing_and_added_settings():
    assert core.drift(DECLARED, DECLARED) == []
    d = core.drift({"a": {"x": "1", "y": "2"}}, {"a": {"x": "9", "z": "3"}})
    assert [(i["setting"], i["kind"]) for i in d] == [("x", "changed"), ("y", "missing"), ("z", "added by hand")]


def test_api_plans_the_sample_and_refuses_bad_input():
    assert client.get("/health").status_code == 200
    s = client.get("/api/sample").json()
    assert s["servers"] == SERVERS and s["live"] == LIVE
    out = client.post("/api/plan", json={"servers": SERVERS, "live": LIVE}).json()
    assert out["waves"] and out["drift"] and out["waves"][0]["go"] and not out["waves"][1]["go"]
    for bad in ([], {"servers": "x"}, {"servers": [{}]}, {"servers": [server("a"), server("a")]},
                {"servers": [server("a", patch_days="soon")]}, {"servers": [server('a"; x')]}):
        r = client.post("/api/plan", json=bad)
        assert r.status_code == 422 and r.json()["detail"], bad
    assert client.post("/api/plan", content=b"x" * 70000).status_code == 413
    assert client.post("/api/plan", content=b"not json").status_code == 422
