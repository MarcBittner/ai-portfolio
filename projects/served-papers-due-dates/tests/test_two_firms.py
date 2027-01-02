"""Firm B asks every address of the service with Firm A's ids. Each time: 404."""

from duedates.api import app

OPEN = {("GET", "/health"), ("GET", "/api/session"), ("POST", "/api/session/switch"), ("POST", "/api/reset"),
        ("GET", "/api/bundles")}


def addresses():
    return {(m, r.path) for r in app.routes if hasattr(r, "methods") for m in r.methods
            if r.path != "/openapi.json"}


def test_every_address_as_firm_b_with_firm_a_ids(client, case):
    base, matter = case
    approved = client.post(f"{base}/approvals", json={"approvals": [
        {"line_id": x["id"], "fingerprint": x["fingerprint"]} for x in matter["lines"]]}).json()
    later = client.post(f"{base}/papers", json={"next": "extension"}).json()
    ids = {"matter_id": matter["matter_id"], "paper_id": later["papers"][-1]["id"],
           "entry_id": later["history"][-1]["entry_id"], "approval_id": approved["lines"][1]["approval_id"]}
    bodies = {"/api/matters/{matter_id}/papers": {"next": "trial_moved"},
              "/api/matters/{matter_id}/approvals": {"approvals": [
                  {"line_id": later["lines"][0]["id"], "fingerprint": later["lines"][0]["fingerprint"]}]}}

    protected = sorted(addresses() - OPEN)
    assert {path for _, path in protected} == {p for _, p in addresses() if "{matter_id}" in p}
    for method, path in protected:
        as_a = client.request(method, path.format(**ids), json=bodies.get(path))
        assert as_a.status_code in (200, 409), (method, path, "Firm A itself must reach this")

    assert client.post("/api/session/switch").json()["firm"] == "B"
    own = client.get("/api/session").json()["matter_id"]
    asked = 0
    for method, path in protected:
        # Firm A's case id, and Firm B's own case with Firm A's ids inside it.
        tries = [ids] + ([dict(ids, matter_id=own)] if path.split("}", 1)[1].count("{") or path.endswith("/approvals") else [])
        for filled in tries:
            answer = client.request(method, path.format(**filled), json=bodies.get(path))
            assert answer.status_code == 404, (method, path, filled["matter_id"] == own, answer.text)
            asked += 1
    assert asked == 11  # 7 with Firm A's case id, 4 with its other ids inside Firm B's own case


def test_firm_b_sees_its_one_line_and_nothing_of_firm_a(client, case):
    base, matter = case
    client.post(f"{base}/approvals", json={"approvals": [
        {"line_id": x["id"], "fingerprint": x["fingerprint"]} for x in matter["lines"]]})
    client.post("/api/session/switch")
    mine = client.get(f"/api/matters/{client.get('/api/session').json()['matter_id']}").json()
    assert [x["what"] for x in mine["lines"]] == ["Waiting for Firm A's answers, February 16"]
    assert mine["case"] == matter["case"]
    assert (mine["email"], mine["notes"], mine["next"], mine["lines"][0]["approved"]) == (None, [], [], None)
    assert not {p["id"] for p in mine["papers"]} & {p["id"] for p in matter["papers"]}
