import json

from fastapi.testclient import TestClient

from prodmaster import ai, core, rules
from prodmaster.api import app, reset_state


def fresh():
    return {"decisions": {}, "categories": {}, "suggestions": {}, "fills": {}}


def test_upc_check_digit():
    assert rules.upc_valid("036000291452")
    assert not rules.upc_valid("036000291453")


def test_attributes_from_cryptic_text():
    assert rules.attributes("BV 3/4 BRS FIP 600WOG") == {
        "size": "3/4 in", "material": "Brass", "connection": "Female thread", "rating": "600 WOG"}


def test_automatic_merges_are_right_and_conflicts_wait_for_a_person():
    out = core.build(fresh())
    assert out["match_eval"]["wrong_merges"] == 0
    clash = [q for q in out["queue"] if q["reason"].startswith("Same UPC but")]
    assert clash and "size" in clash[0]["reason"]


def test_reject_keeps_apart_and_approve_merges():
    state = fresh()
    first = core.build(state)
    likely = next(q for q in first["queue"] if not q["reason"].startswith("Same UPC"))
    state["decisions"][likely["pair"]] = True
    merged = core.build(state)
    assert merged["scorecard"]["golden_items"] == first["scorecard"]["golden_items"] - 1
    state["decisions"][likely["pair"]] = False
    kept = core.build(state)
    assert kept["scorecard"]["golden_items"] == first["scorecard"]["golden_items"]
    assert likely["pair"] not in {q["pair"] for q in kept["queue"]}


def test_manufacturer_wins_survivorship_and_pim_wins_description():
    item = core.lookup(fresh(), "AQ-7781")[0]
    assert item["fields"]["part_number"]["feed"] == "Manufacturer file"
    assert item["fields"]["description"]["feed"] == "Product information system"
    assert len(item["sources"]) >= 3


def test_guard_drops_unlisted_category_and_invented_attribute():
    reply = json.dumps({"category": "Toasters", "attributes": {"material": "Titanium", "size": "3/4"}})
    name, kept, dropped = ai.guard(reply, ["PRV 3/4 BRS FIP"])
    assert name is None and kept == {"size": "3/4 in"} and len(dropped) == 2


def test_model_failure_is_labelled():
    def broken(*_):
        raise OSError

    out = ai.suggest(["PRV 3/4 BRS"], chat=broken)
    assert out["source"] == "Keyword guess (no model)"


def test_api_flow_publishes_after_steward_accepts(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    reset_state()
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    before = client.get("/api/state").json()
    item = next(i for i in before["items"] if not i["category"])
    after = client.post("/api/category", json={"golden_id": item["golden_id"],
                                                "category": "Plumbing > Supplies > Thread seal tape"}).json()
    assert after["scorecard"]["uncategorised"] == before["scorecard"]["uncategorised"] - 1
    assert client.post("/api/match", json={"pair": "x|y", "same": True}).status_code == 409
    assert "AQ-7781" in client.get("/api/xref.csv").text
    reset_state()


def test_guard_accepts_numbered_category_and_rejects_free_text_value():
    name, kept, dropped = ai.guard('{"category": 1, "attributes": {"connection": "RED VLV FIP"}}', ["PRESS RED VLV FIP"])
    assert name == "Plumbing > Valves > Ball valves" and kept == {} and "allowed value" in dropped[0]
