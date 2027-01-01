import json

import httpx
import pytest
from fastapi.testclient import TestClient

from callrollout import gateway, main

client = TestClient(main.app)
CALL = "Buyer: We run 46 trucks on RoadTally.\nRep: Who signs?\nBuyer: My brother, Ed Novak. We stop at year end."
ALL = ["fleet_size", "current_provider", "contract_end", "next_meeting", "decision_maker", "main_need"]


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    gateway.recent.clear()


def plan(**body):
    r = client.post("/api/plan", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def chosen(out):
    return {f: v["chosen"] for f, v in out["fields"].items()}


def test_health_and_sample():
    assert client.get("/health").json() == {"status": "ok"}
    s = client.get("/api/sample").json()
    assert len(s["calls"]) == 40 and set(s["fields"]) == set(ALL) and len(s["answers"]["small"]) == 40


def test_beta_sends_gaps_to_the_large_model_and_full_rollout_must_give_one_up():
    beta = plan(settings={"reps": 150})
    full = plan(settings={"reps": 2500})
    assert chosen(beta)["fleet_size"].endswith("small+large") and chosen(beta)["next_meeting"].endswith("small+large")
    gave_up = [f for f in ALL if chosen(full)[f] != chosen(beta)[f]]
    assert len(gave_up) == 1 and full["bill"] <= full["budget"]
    # the same plan at full size would not fit, and the page can say what a bigger budget would bring
    assert full["free"]["bill"] > full["budget"] and full["free"]["total"] < full["total"]
    assert beta["free"]["total"] == pytest.approx(beta["total"])


def test_the_sample_starts_with_one_field_the_forty_calls_cannot_prove():
    out = plan()
    assert [f for f, v in out["fields"].items() if v["mode"] == "confirm"] == ["fleet_size"]


def test_bill_by_hand():
    # 2,500 reps x 4 calls x 21 days = 210,000 calls.
    # Large on all: 6,400 tokens in at $5 and 6 x 20 out at $25 a million
    out = plan(settings={"reps": 2500})
    assert out["compare"]["large"]["bill"] == pytest.approx(210_000 * (6400 * 5 + 120 * 25) / 1e6)


def test_a_limit_forty_calls_cannot_prove_sends_every_field_to_the_rep():
    out = plan(limits=dict.fromkeys(ALL, 5))
    assert {v["mode"] for v in out["fields"].values()} == {"confirm"}
    small = next(o for o in out["fields"]["main_need"]["options"] if o["option"] == "small")
    assert small["needed"] == 59


def test_pins_hold_and_an_unknown_pin_is_refused():
    assert chosen(plan(pins={"main_need": "rules"}))["main_need"] == "rules"
    assert client.post("/api/plan", json={"pins": {"main_need": "run"}}).status_code == 422
    assert client.post("/api/plan", json={"pins": {"colour": "rules"}}).status_code == 422


def test_added_run_competes_and_is_scored():
    text = client.get("/api/example-run").json()["csv"]
    out = plan(run={"csv": text}, settings={"run_price": 0})
    assert out["run"]["stopped"] == 2
    run = next(o for o in out["fields"]["fleet_size"]["options"] if o["option"] == "run")
    assert run["wrong"] == 4 and run["mode"] == "confirm"


def test_bad_input_gets_a_sentence():
    got = client.post("/api/plan", json={"settings": {"reps": 0}}).json()["detail"]
    assert got == "Reps must be at least 1."
    for body in ({"settings": {"reps": 0}}, {"settings": {"reps": "many"}}, {"limits": {"fleet_size": 101}},
                 {"run": {"csv": "x"}}, {"run": {"csv": "y" * 300_000}}):
        r = client.post("/api/plan", json=body)
        assert r.status_code == 422 and isinstance(r.json()["detail"], str), body
    assert client.post("/api/plan", content=b"{").status_code == 422
    assert client.post("/api/plan", content=b"x" * 2_000_000).status_code == 413


def attempt(routes=None, text=CALL, modes=None):
    routes = {**dict.fromkeys(ALL, "small"), **(routes or {})}
    r = client.post("/api/try", json={"text": text, "date": "2026-10-01", "routes": routes,
                                     "modes": modes or dict.fromkeys(ALL, "auto")})
    assert r.status_code == 200, r.text
    return r.json()


def answering(monkeypatch, replies):
    """Stands in for the gateway; replies maps a model name to its answer text or an error."""
    asked = []

    def post(url, json=None, **kw):
        asked.append(json)
        got = replies[json["model"]]
        if isinstance(got, Exception):
            raise got
        body = {"choices": [{"message": {"content": got}}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    monkeypatch.setattr(gateway.httpx, "post", post)
    return asked


def test_without_a_model_rules_answer_and_nothing_writes_itself():
    out = attempt()
    assert out["by"] == "rules" and "no model" in out["note"].lower()
    assert out["fields"]["fleet_size"] == {"value": "46", "quote": "We run 46 trucks on RoadTally.", "by": "rules",
                                           "action": "confirm", "note": out["fields"]["fleet_size"]["note"]}
    assert out["fields"]["decision_maker"]["action"] == "ask"
    # a field whose plan is the rule keeps its right to write itself
    assert attempt({"fleet_size": "rules"})["fields"]["fleet_size"]["action"] == "auto"


def test_model_answers_are_checked_and_gaps_climb_to_the_large_model(monkeypatch):
    small = {"fleet_size": ["46", "We run 46 trucks"], "decision_maker": ["Bo Rask", "Bo Rask signs"],
             "contract_end": ["", ""]}
    large = {"contract_end": ["2026-12", "We stop at year end"]}
    asked = answering(monkeypatch, {"small": "```json\n" + json.dumps(small) + "\n```", "large": json.dumps(large)})
    out = attempt({"contract_end": "small+large"})
    f = out["fields"]
    assert (f["fleet_size"]["action"], f["fleet_size"]["by"]) == ("auto", "small")
    assert f["decision_maker"]["action"] == "ask" and "quote" in f["decision_maker"]["note"]
    assert (f["contract_end"]["value"], f["contract_end"]["by"]) == ("2026-12", "large")
    assert len(asked) == 2 and "main_need" not in asked[1]["messages"][1]["content"].split("\n")[0]


@pytest.mark.parametrize("reply", [
    httpx.ConnectError("down"), httpx.ReadTimeout("slow"), "no json here", "[1]", '{"fleet_size": 7}'])
def test_a_dead_or_babbling_model_ends_in_rules(monkeypatch, reply):
    answering(monkeypatch, {"small": reply, "large": reply})
    out = attempt({"contract_end": "small+large"})
    assert out["fields"]["decision_maker"]["action"] == "ask"
    assert out["fields"]["fleet_size"]["action"] != "auto"


def test_the_gateway_is_not_called_without_end(monkeypatch):
    asked = answering(monkeypatch, {"small": "{}", "large": "{}"})
    for _ in range(gateway.PER_HOUR + 3):
        out = attempt()
    assert len(asked) == gateway.PER_HOUR and out["by"] == "rules"


def test_try_refuses_nonsense():
    base = {"text": CALL, "date": "2026-10-01", "routes": {}, "modes": {}}
    for change in ({"text": "  "}, {"text": "x" * 12_001}, {"date": "yesterday"}, {"routes": {"fleet_size": "magic"}}):
        assert client.post("/api/try", json={**base, **change}).status_code == 422


def test_a_recorded_run_can_be_pasted_back(monkeypatch, capsys):
    from callrollout import record
    answering(monkeypatch, {"mine": '{"current_provider": ["RoadTally", "RoadTally"]}'})
    monkeypatch.setattr("sys.argv", ["record", "--model", "mine"])
    assert record.main() == 0
    out = plan(run={"csv": capsys.readouterr().out})
    assert out["run"]["missing"] == 0 and out["run"]["answers"]["C01"]["current_provider"]["value"] == "RoadTally"


def test_a_call_day_at_the_end_of_the_calendar_is_no_crash():
    body = {"text": "Rep: December 30 then?", "date": "9999-03-01", "routes": {}, "modes": {}}
    assert client.post("/api/try", json=body).status_code == 200


def test_an_added_run_cannot_read_a_new_call_and_the_page_says_so():
    out = attempt(dict.fromkeys(ALL, "run"))
    assert "added run" in out["note"] and "needed no model" not in out["note"]
    assert out["fields"]["fleet_size"]["action"] == "confirm"


def test_input_errors_use_plain_words():
    base = {"text": CALL, "routes": {}, "modes": {}}
    assert client.post("/api/try", json={**base, "date": ""}).json()["detail"] == "Choose the day of the call."
    got = client.post("/api/plan", json={"settings": {"reps": 2.5}}).json()["detail"]
    assert got == "Reps must be a whole number."


def test_api_answers_are_never_kept_by_a_cache():
    for path in ("/api/sample", "/api/example-run", "/api/nope"):
        assert client.get(path).headers["cache-control"] == "private, no-store"
