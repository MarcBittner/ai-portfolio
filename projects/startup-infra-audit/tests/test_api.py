def scan(client, sid="s1", **kw):
    return client.post("/api/scan", json={"session": sid, **kw})


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_scan_fix_patch_flow(client):
    snap = scan(client).json()
    assert len(snap["findings"]) == 23 and snap["scores"]["overall"] < 80
    top = snap["findings"][0]
    after = client.post("/api/fix", json={"session": "s1", "id": top["id"]}).json()
    assert len(after["findings"]) == 22 and after["scores"]["overall"] >= snap["scores"]["overall"]
    assert top["id"] not in {f["id"] for f in after["findings"]}
    assert after["last"]["rule"] == top["rule"] and len(after["applied"]) == 1
    assert "+++ b/" in client.get("/api/patch", params={"session": "s1"}).text


def test_cost_numbers_accumulate(client):
    snap = scan(client).json()
    over = next(f for f in snap["findings"] if f["rule"] == "COST-OVERSIZED")
    after = client.post("/api/fix", json={"session": "s1", "id": over["id"]}).json()
    assert after["saved_usd_month"] == over["usd_month"] > 0


def test_unfixable_is_409(client):
    snap = scan(client).json()
    f = next(f for f in snap["findings"] if not f["fixable"])
    assert client.post("/api/fix", json={"session": "s1", "id": f["id"]}).status_code == 409


def test_bring_your_own_files(client):
    r = scan(client, files={"Dockerfile": "FROM node:latest\nCMD [\"x\"]\n"})
    assert r.status_code == 200 and {f["rule"] for f in r.json()["findings"]} == {"DOCKER-LATEST", "DOCKER-ROOT"}
    assert scan(client, files={"notes.txt": "hi"}).status_code == 422


def test_explain_offline_label(client):
    snap = scan(client).json()
    out = client.post("/api/explain", json={"session": "s1", "id": snap["findings"][0]["id"]}).json()
    assert out["tier"] == "offline" and out["grounded"]
    b = client.post("/api/brief", json={"session": "s1"}).json()
    assert b["tier"] == "offline" and "Fix first" in b["text"]


def test_unknown_session_and_sample(client):
    assert client.get("/api/state", params={"session": "nope"}).status_code == 404
    assert scan(client, sample="zzz").status_code == 404


def test_clean_sample(client):
    snap = scan(client, sample="clean").json()
    assert snap["findings"] == [] and snap["scores"]["overall"] == 100


def test_session_cap(client):
    from infraaudit import api
    for i in range(305):
        scan(client, sid=f"x{i}", sample="clean")
    assert len(api.store._items) <= 300
