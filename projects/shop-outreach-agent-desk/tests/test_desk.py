from datetime import date

from fastapi.testclient import TestClient

from outreach_desk import agent, clean, decide
from outreach_desk.api import app

TODAY = date(2026, 1, 15)
client = TestClient(app)


def by_id(settings=None):
    return {d["id"]: d for d in decide.decide(decide.CUSTOMERS, settings or decide.Settings(), TODAY)}


def test_booking_flow():
    r = agent.reply("yes please", {})
    assert r["action"] == "offer_slots"
    r = agent.reply("Thursday works", r["state"])
    assert r["action"] == "book" and r["state"]["slot"] == "Thu 15:00"


def test_ambiguous_day_needs_hour():
    st = {"stage": "offered"}
    assert agent.reply("tuesday 1pm", st)["state"]["slot"] == "Tue 13:00"
    assert agent.reply("tuesday 9", st)["state"]["slot"] == "Tue 9:00"
    assert agent.reply("tuesday", st)["action"] == "clarify"


def test_safety_and_dispute_hand_off_to_person():
    assert agent.reply("I smell gas near the furnace", {})["handoff_reason"].startswith("Possible safety")
    assert agent.reply("This is a scam, I want a refund", {})["action"] == "handoff:upset"
    assert agent.reply("how much for a new unit?", {})["action"] == "handoff:pricing"


def test_stop_beats_everything_and_two_misses_hand_off():
    assert agent.reply("stop, I want a refund", {})["action"] == "opt_out"
    st = {"stage": "offered"}
    r = agent.reply("hmm", st)
    assert agent.reply("what?", r["state"])["handoff"] is True


def test_decisions_explain_each_customer():
    d = by_id()
    assert d["c1"]["action"] == "contact" and "months" in d["c1"]["reason"]
    assert d["c4"]["action"] == "skip" and "not to be texted" in d["c4"]["reason"]
    assert d["c6"]["action"] == "skip" and "limit 2" in d["c6"]["reason"]
    assert d["c5"]["action"] == "wait" and d["c5"]["send_on"] == "2026-01-18"
    assert all(x["reason"] for x in d.values())


def test_settings_change_who_is_contacted():
    loose = by_id(decide.Settings(maintenance_months=36, lapsed_months=72))
    assert loose["c1"]["action"] == "wait"
    assert by_id(decide.Settings(max_texts_per_30d=4))["c6"]["action"] == "contact"


def test_pause_override():
    assert by_id(decide.Settings(paused=["c1"]))["c1"]["action"] == "skip"


def test_clean_merges_rejects_and_flags():
    r = clean.clean(clean.SAMPLE)
    assert [c["name"] for c in r["customers"]] == ["Dana Ruiz", "Sam Okafor", "Priya Nair", "Marta Vega"]
    assert r["merged"][0]["into_row"] == 2
    assert r["rejected"][0]["row"] == 6 and "phone" in r["rejected"][0]["why"] and "date" in r["rejected"][0]["why"]
    assert r["customers"][0]["phone"] == "+15550102231"
    assert next(c for c in r["customers"] if c["name"] == "Marta Vega")["do_not_text"] is True
    assert next(c for c in r["customers"] if c["name"] == "Sam Okafor")["system_age"] is None


def test_api_round_trip():
    assert client.get("/health").json() == {"ok": True}
    d = client.post("/api/v1/decisions", json={"paused": ["c2"]}).json()["decisions"]
    assert next(x for x in d if x["id"] == "c2")["action"] == "skip"
    assert client.post("/api/v1/decisions", json={"maintenance_months": 1}).status_code == 422
    assert len(client.post("/api/v1/clean", json={"csv": clean.SAMPLE}).json()["customers"]) == 4
    assert client.get("/").status_code == 200
