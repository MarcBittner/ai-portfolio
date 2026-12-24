from fastapi.testclient import TestClient

from cutover.api import app
from cutover.data import BY_ID, PEOPLE
from cutover.notice import draft, facts, problems
from cutover.plan import MAILBOX_LIMIT_GB, access, findings, reconcile, state, waves

client = TestClient(app)
ALL = {f["id"] for f in findings(set()) if f["level"] == "blocks"}


def names(plan):
    return [{p["id"] for p in w["people"]} for w in plan["waves"]]


def test_every_blocking_rule_is_seeded():
    rules = {f["rule"] for f in findings(set())}
    assert rules == {"mfa", "mailbox", "script", "badname", "longpath", "orphan", "clash", "form", "external", "group"}
    assert BY_ID["fhaddad"].mail_gb > MAILBOX_LIMIT_GB


def test_blocked_people_are_held_until_fixed():
    held = {p["id"] for p in waves(set(), 8, 600)["held"]}
    assert "fhaddad" in held and "gnovak" in held
    after = waves(ALL, 8, 600)
    assert after["held"] == []
    assert set().union(*names(after)) == {p.id for p in PEOPLE if p.status != "left"}


def test_limits_and_delegates():
    for size in (2, 5, 8, 30):
        plan = waves(ALL, size, 600)
        assert all(len(w["people"]) <= size for w in plan["waves"])
        for a, b in (("cokafor", "dlarsen"), ("vokoye", "wsilva")):
            assert any({a, b} <= w for w in names(plan))
    assert names(waves(ALL, 8, 600))[0] == {"arivera", "bchen"}


def test_a_second_pass_repairs_mail_but_not_meetings():
    wave = waves(set(), 8, 600)["waves"][0]["people"]
    rows = {r["id"]: r for r in reconcile(wave, set())}
    assert rows["arivera"]["next"] == "Run a second copy pass"
    again = {r["id"]: r for r in reconcile(wave, {"arivera", "bchen"})}
    assert again["arivera"]["clean"]
    assert not again["bchen"]["clean"]


def test_access_changes():
    rows = access(set())
    assert any(c["person"] == "Uma Brandt" and c["verb"] == "remove" and c["what"] == "it-admins" for c in rows)
    assert any(c["person"] == "Devi Park" and c["verb"] == "disable" for c in rows)
    assert any(c["person"] == "Yael Haines" and c["verb"] == "add" for c in rows)


def test_model_draft_is_checked():
    f = facts("arivera", set(), 8, 600)
    good = f"Alma, on {f['night']} you move to Microsoft 365. Your address stays {f['email']}. {f['todo'][0]}."
    assert problems(good, f) == []
    assert draft("arivera", set(), 8, 600, ask=lambda _: (good, "m"))["source"] == "m"
    assert "a to-do is missing" in problems(good.replace(f["todo"][0], ""), f)
    bad = draft("arivera", set(), 8, 600, ask=lambda _: (good + " Call 911 by March 3.", "m"))
    assert bad["source"] == "template" and "911" in bad["note"]

    def down(_):
        raise OSError("timeout")

    assert draft("arivera", set(), 8, 600, ask=down)["source"] == "template"


def test_api():
    assert client.get("/health").json() == {"status": "ok"}
    assert "cutover desk" in client.get("/").text
    body = client.post("/api/state", json={}).json()
    assert body == client.post("/api/state", json={"fixed": []}).json()
    assert body["summary"]["held"] == state(set(), 8, 600, set(), set())["summary"]["held"] > 0
    assert client.post("/api/notice", json={"user": "dpark"}).status_code == 404
    assert client.post("/api/state", json={"size": 1}).status_code == 422
