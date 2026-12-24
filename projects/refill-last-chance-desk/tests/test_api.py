from fastapi.testclient import TestClient

from refill.main import app

c = TestClient(app)


def ask(**change):
    return c.post("/api/outreach", json={**c.get("/api/sample").json(), **change})


def test_health_and_no_shared_cache():
    assert c.get("/health").json() == {"ok": True}
    assert c.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert ask().headers["cache-control"] == "private, no-store"


def test_the_sample_shows_the_problem():
    a = ask().json()
    t = a["totals"]
    assert t["ours"]["reached"] > t["usual"]["reached"]
    assert t["ours"]["wasted"] == 0
    causes = dict(a["client"]["groups"])
    assert causes["Not explained"] == 1 and len(causes) == 5


def test_timeline_shows_both_counts_and_ends_at_the_same_answer():
    a = ask().json()
    row = next(r for r in a["client"]["rows"] if r["off"] == ["hospital"])
    q = {k: v for k, v in c.get("/api/sample").json().items() if k not in ("per_day", "lead", "goals")}
    t = c.post("/api/timeline", json={**q, "member": row["member"], "measure": row["measure"], "off": row["off"]}).json()
    assert [v["name"] for v in t["views"]] == ["Our count", "Their count"]
    assert abs(t["views"][1]["pdc"] - row["theirs"]) <= 0.5
    assert abs(t["views"][0]["pdc"] - row["ours"]) < 1e-9


def test_refusals_say_what_is_wrong():
    assert "Missing" in ask(claims="a,b\n1,2\n").json()["detail"]
    assert ask(today="tomorrow").status_code == 422
    assert ask(per_day=0).status_code == 422
    assert "not a percentage" in ask(client="member_id,measure,pdc\nM-1001,statin,high\n").json()["detail"]
    assert "no fill" in ask(members="member_id,enrolled_to\n").json()["detail"]
    r = c.post("/api/timeline", json={**c.get("/api/sample").json(), "member": "nobody", "measure": "ras"})
    assert r.status_code == 422 and "nobody" in r.json()["detail"]
