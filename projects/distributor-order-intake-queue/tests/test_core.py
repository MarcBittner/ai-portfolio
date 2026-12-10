from fastapi.testclient import TestClient

from orderintake import intake, llm, queue
from orderintake.api import app


def test_clean_order_is_ready_to_post():
    o = intake.read_order(intake.SAMPLES["Electrical reorder"], use_model=False)
    assert o["po"] == "E-10482"
    assert [ln["sku"] for ln in o["lines"]] == ["EL-NM122-250", "EL-EMT050", "EL-BRK20-GFCI"]
    assert o["total_cents"] == 10 * 11840 + 40 * 785 + 6 * 5400
    assert o["can_post"]


def test_vague_line_is_held_not_guessed():
    o = intake.read_order(intake.SAMPLES["Plumbing, one vague line"], use_model=False)
    by_text = {ln["text"]: ln for ln in o["lines"]}
    pex = by_text["pex tubing 1/2 100 ft"]
    assert pex["status"] == "review" and pex["sku"] is None
    assert {c["sku"] for c in pex["candidates"]} == {"PL-PEXA050", "PL-PEXA050B"}
    assert by_text["copper pipe 3/4"]["sku"] == "PL-COP075"
    assert by_text["copper 90 elbow 1/2"]["sku"] == "PL-ELB050"
    assert not o["can_post"]


def test_unknown_item_and_other_sample():
    o = intake.read_order(intake.SAMPLES["HVAC and roofing"], use_model=False)
    assert [ln["sku"] for ln in o["lines"]] == [
        "HV-COND3T", "HV-LINE38", "RF-SHG-CHAR", "RF-UNDER10", None]
    assert o["lines"][-1]["status"] == "no_match"


def test_wrong_size_never_matches():
    status, options = intake.match("copper pipe 2/3")
    assert status == "no_match" and not options


def test_model_choice_outside_candidates_is_dropped(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("9", "x", "m", ""))
    _, options = intake.match("pex tubing 1/2 100 ft")
    assert intake.ask_model("pex", "", options)["sku"] is None
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("1", "x", "m", ""))
    assert intake.ask_model("pex", "", options)["sku"] == options[0].sku


def test_model_suggestion_is_never_applied(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("1", "x", "m", ""))
    o = intake.read_order(intake.SAMPLES["Plumbing, one vague line"])
    held = [ln for ln in o["lines"] if ln["status"] == "review"]
    assert held and all(ln["sku"] is None and ln["suggestion"]["sku"] for ln in held)


def test_unique_key_stops_duplicates_through_crashes():
    safe = queue.run(crash_pct=8, idempotent=True)
    unsafe = queue.run(crash_pct=8, idempotent=False)
    assert safe["worker_crashes"] > 0
    assert safe["duplicates_in_erp"] == 0 and safe["duplicates_blocked"] > 0
    assert unsafe["duplicates_in_erp"] > 0
    assert safe["lost"] == 0 == unsafe["lost"]


def test_fair_share_protects_existing_customers():
    def worst(r):
        return max(c["p95_wait_s"] for c in r["customers"] if c["name"] != queue.NEW_CUSTOMER)

    assert worst(queue.run(fair=True)) * 5 < worst(queue.run(fair=False))


def test_every_order_is_accounted_for():
    r = queue.run(erp_error_pct=40, crash_pct=10, workers=4, burst=100)
    assert r["lost"] == 0
    assert r["posted_to_erp"] + r["set_aside_for_person"] >= r["orders"]


def test_api():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    assert "Distributor order intake" in c.get("/").text
    r = c.post("/api/order", json={"text": "PO A-100\n2 ball valve 3/4", "use_model": False})
    assert r.json()["can_post"]
    assert c.post("/api/surge", json={"burst": 50}).json()["lost"] == 0
    assert c.post("/api/surge", json={"burst": 5000}).status_code == 422
