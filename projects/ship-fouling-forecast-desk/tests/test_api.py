import json
import math
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from fouling import main, report

client = TestClient(main.app)
TEXT = "Diver at Santos, 12 June. Untreated patch: about 41 % slime after 6 days. No barnacles on the patch."


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def sample():
    return client.get("/api/sample").json()


def body(s, extra=0):
    return {"ports": s["ports"], "ships": s["ships"], "costs": s["costs"], "readings": s["readings"] + s["next"][:extra]}


def test_health():
    assert client.get("/health").status_code == 200


def test_the_sample_story():
    s = sample()
    start, warm, odd, dive = (client.post("/api/plan", json=body(s, n)).json() for n in range(4))

    def doses(answer, ship):
        return {x["port"]: x["dose"] for x in next(p for p in answer["plans"] if p["ship"] == ship)["stays"]}

    second, third = s["next"][1:3]
    # One ship finds more growth than expected, and another ship treats harder there before it arrives.
    assert doses(start, "Borealis") != doses(warm, "Borealis")
    assert warm["readings"][-1]["state"] == "used"
    # A sensor far off the forecast changes nothing, and the answer says what believing it would have cost.
    assert odd["readings"][-1]["state"] == "held"
    assert odd["ports"] == warm["ports"] and odd["plans"] == warm["plans"]
    assert odd["believed"]["ship"] == "Cygnus" and odd["believed"]["loss"] > 0
    assert odd["believed"]["doses"] != [x["dose"] for x in next(p for p in odd["plans"] if p["ship"] == "Cygnus")["stays"]]
    assert warm["believed"] is None and dive["believed"] is None
    # The diver settles it, and the sensor's earlier readings go too.
    assert dive["bad_sensors"] == [second["ship"]] == [third["ship"]]
    dropped = [r for r in dive["readings"] if r["ship"] == second["ship"] and r["source"] == "sensor"]
    assert len(dropped) == 5 and all(r["state"] == "dropped" for r in dropped)


def test_the_numbers_the_readme_names():
    s = sample()
    start, warm, odd, dive = (client.post("/api/plan", json=body(s, n)).json() for n in range(4))

    def days(answer, port):
        return round(next(p["days"] for p in answer["ports"] if p["name"] == port), 1)

    def stay(answer, ship, port):
        return next(x for p in answer["plans"] if p["ship"] == ship for x in p["stays"] if x["port"] == port)

    assert round(sum(p["timer"] - p["cost"] for p in start["plans"])) == 41_411
    assert (days(start, "Santos"), days(warm, "Santos")) == (2.4, 1.4)
    assert [stay(a, "Borealis", "Santos")["dose"] for a in (start, warm)] == ["medium", "high"]
    assert [stay(warm, "Borealis", p)["dose"] for p in ("Durban", "Tema")] == ["low", "low"]
    assert (round(odd["readings"][-1]["low"]), round(odd["readings"][-1]["high"])) == (25, 76)
    assert round(odd["believed"]["loss"]) == 18_681
    santos = stay(dive, "Borealis", "Santos")["other"]
    assert round(santos["medium"] - santos["high"]) == 1_240


def test_the_range_of_days_covers_the_luck_of_one_stay():
    s = sample()
    ports = client.post("/api/plan", json=body(s) | {"readings": []}).json()["ports"]
    santos = next(p for p in ports if p["name"] == "Santos")
    # By hand: 26.6 degrees in March and rich water give 5 * e^(0.6 * 0.66 + 0.3) = 10.03% a day, and 22.31 / 10.03 = 2.22 days.
    assert santos["days"] == pytest.approx(2.225, abs=0.002)
    # Squares of what is not known: level, port, season, stay, 0.66 of warmth and 1 of food.
    sd = (0.5**2 + 0.6**2 + 0.3**2 + 0.25**2 + (0.3 * 0.6598) ** 2 + 0.25**2) ** 0.5
    assert santos["soonest"] == pytest.approx(santos["days"] / math.exp(1.28 * sd), rel=0.001)


def test_two_visitors_do_not_share_anything():
    s = sample()
    a = client.post("/api/plan", json=body(s)).json()
    client.post("/api/plan", json=body(s, 3))
    assert client.post("/api/plan", json=body(s)).json() == a


@pytest.mark.parametrize("change, words", [
    (lambda b: b["readings"][0].update(slime=140), "slime"),
    (lambda b: b["readings"][0].update(port="Atlantis"), "Atlantis"),
    (lambda b: b["ships"][0]["stays"].clear(), "stay"),
    (lambda b: b["ships"][0].update(budget=-1), "budget"),
    (lambda b: b["readings"].append(b["readings"][0]), "twice"),
    (lambda b: b["ships"][0].update(stays=b["ships"][0]["stays"] * 9), "stay"),
])
def test_wrong_input_gets_a_plain_reason(change, words):
    b = body(sample())
    change(b)
    r = client.post("/api/plan", json=b)
    assert r.status_code == 422
    assert words in r.json()["reason"]


def test_not_a_number_is_refused():
    raw = json.dumps(body(sample())).replace('"slime": ', '"slime": NaN, "x": ', 1)
    assert client.post("/api/plan", content=raw, headers={"content-type": "application/json"}).status_code == 422


def read(text=TEXT):
    return client.post("/api/report", json={"text": text, "ports": ["Santos", "Rotterdam"]})


def test_rules_read_a_diver_report():
    assert read().json() == {"port": "Santos", "days": 6, "slime": 41, "source": "rules", "why": "No model is connected."}


@pytest.mark.parametrize("text, words", [
    ("Diver at Santos, all fine.", "percent"),
    ("Patch 30% slime after 4 days.", "port"),
    ("Santos: 30% slime.", "days"),
    ("Santos and Rotterdam: 30% slime after 4 days.", "more than one port"),
    ("Santos: 30% slime on the patch, 45% slime on the rudder, after 4 days.", "more than one"),
    ("", "empty"),
])
def test_an_unclear_report_is_refused_with_the_missing_part(text, words):
    r = read(text)
    assert r.status_code == 422 and words in r.json()["reason"]


@pytest.mark.parametrize("text", ["Santos: 40-50% slime after 6 days.", "Santos: 40 to 50 percent after 6 days.", "Santos: 40% slime after 6 - 9 days."])
@pytest.mark.parametrize("answer", [None, '{"port": "Santos", "days": 6, "slime": 50}'])
def test_a_range_is_not_read_as_its_last_number(monkeypatch, text, answer):
    if answer:
        model_says(monkeypatch, answer)
    r = read(text)
    assert r.status_code == 422 and "range" in r.json()["reason"]


def test_a_dash_between_days_and_percent_is_no_range():
    assert read("Santos, 6 days - 41% slime.").json()["slime"] == 41


def model_says(monkeypatch, answer):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model.test/v1")

    def gateway(request):
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(200, json={"choices": [{"message": {"content": answer}}]})
    # The test client is an httpx client too, so only the name inside the module is replaced.
    fake = SimpleNamespace(Client=lambda **kw: httpx.Client(transport=httpx.MockTransport(gateway), **kw))
    monkeypatch.setattr(report, "httpx", fake)


def test_a_model_answer_is_used_when_the_text_backs_it(monkeypatch):
    model_says(monkeypatch, '{"port": "Santos", "days": 6, "slime": 41}')
    assert read().json()["source"] == "model"


@pytest.mark.parametrize("answer", [
    '{"port": "Santos", "days": 6, "slime": 14}', '{"port": "Rotterdam", "days": 6, "slime": 41}', '{"port": "Santos", "days": 41, "slime": 6}',
    "I think it is fine", "[]", httpx.ConnectError("down"), httpx.ReadTimeout("slow"),
])
def test_a_wrong_or_missing_model_falls_back_to_rules(monkeypatch, answer):
    model_says(monkeypatch, answer)
    got = read().json()
    assert (got["source"], got["slime"], got["days"], got["port"]) == ("rules", 41, 6, "Santos")
    assert got["why"]


def test_the_day_cap_stops_model_calls(monkeypatch):
    model_says(monkeypatch, '{"port": "Santos", "days": 6, "slime": 41}')
    monkeypatch.setattr(report, "DAY_CAP", 0)
    assert read().json()["source"] == "rules"


@pytest.mark.parametrize("change, reason", [
    (lambda b: b["readings"][0].update(slime=140), "Reading 1, slime: must be at most 100."),
    (lambda b: b["readings"][2].update(month=3.5), "Reading 3, month: must be a whole number."),
    (lambda b: b["ships"][1].update(fuel=None), "Ship 2, fuel: must be a number."),
    (lambda b: b["ships"][0]["stays"][1].update(days=0), "Ship 1, stay 2, days: must be at least 1."),
    (lambda b: b.update(readings=b["readings"] * 40), "Readings: at most 400."),
    (lambda b: b["ships"][0].update(name=""), "Ship 1, name: must not be empty."),
])
def test_the_reason_names_the_field_in_plain_words(change, reason):
    b = body(sample())
    change(b)
    assert client.post("/api/plan", json=b).json()["reason"] == reason
