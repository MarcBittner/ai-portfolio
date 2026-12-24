import json
import random
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from darksite.main import app
from darksite.network import NetworkIn, load
from darksite.work import Settings, plan, simulate

client = TestClient(app)
SAMPLE = client.get("/api/sample").json()


def ask(**change):
    return client.post("/api/plan", json=SAMPLE | change)


def test_the_first_screen_says_what_the_list_of_end_dates_does_not():
    got = ask().json()
    assert got["first"] == {
        "site": "RIDGE",
        "day": "2027-02-09",
        "why": "The CRL of OUTER-CA-1 on RIDGE-OUT ends on Feb 9, 2027",
        "says": "2027-09-22",
        "list_day": "2027-03-02",
    }
    assert got["lanes"]["plan"]["days_dark"] == 0
    # To July 10: RIDGE from February 9 (151 days), CEDAR and FLINT from April 6 (95 days each).
    assert got["lanes"]["list"]["days_dark"] == 151 + 95 + 95
    # CEDAR from March 2 (130 days), FLINT from April 20 (81 days), RIDGE 151 days.
    assert got["lanes"]["nothing"]["days_dark"] == 130 + 81 + 151


def test_the_latest_day_is_one_day_before_the_harm():
    got = ask().json()
    trip = next(o for o in got["orders"] if o["id"] == "RIDGE-1")
    # The hub changes to the new CA on February 3. RIDGE has to trust it by the end of that day.
    assert (trip["day"], trip["latest"], trip["ask_by"]) == ("2027-02-02", "2027-02-03", "2027-01-12")
    assert ask(edits={"RIDGE-1": {"day": "2027-02-03"}}).json()["lanes"]["plan"]["days_dark"] == 0
    late = ask(edits={"RIDGE-1": {"day": "2027-02-04"}}).json()
    assert late["lanes"]["plan"]["dark"]["RIDGE"][0]["from"] == "2027-02-03"
    assert late["lanes"]["plan"]["days_dark"] == 2
    assert next(o for o in late["orders"] if o["id"] == "RIDGE-1")["latest"] == "2027-02-03"


def test_skipping_and_impossible_changes():
    got = ask(edits={"CEDAR-1": {"skip": True}}).json()
    assert got["lanes"]["plan"]["dark"]["CEDAR"][0]["from"] == "2027-02-03"
    assert next(o for o in got["orders"] if o["id"] == "CEDAR-1")["skipped"]
    early = ask(edits={"RIDGE-1": {"day": "2027-01-20"}}).json()
    assert "21 days" in next(o for o in early["orders"] if o["id"] == "RIDGE-1")["blocked"]
    assert "Today is" in ask(edits={"RIDGE-1": {"day": "2026-12-01"}}).json()["error"]
    assert "Back to the plan" in ask(edits={"NOWHERE-1": {"skip": True}}).json()["error"]


def test_fewer_trips_have_a_price():
    rows = ask().json()["trips"]
    assert [(r["trips"], r["stolen"]) for r in rows] == [(7, 30), (3, 60), (2, 90), (1, None)]


def test_what_is_wrong_whatever_the_date():
    found = {(f["gateway"], f["text"].split(".")[0]) for f in ask().json()["findings"]}
    assert ("HUB-IN", "It trusts OUTER-CA-1, the CA of the other tunnel") in found
    assert any(g == "FLINT-IN" and "P-256" in t for g, t in found)
    assert {g for g, t in found if "but OUTER-CA-1 ends" in t} == {"HUB-OUT", "FLINT-OUT", "RIDGE-OUT"}


@pytest.mark.parametrize(
    ("change", "words"),
    [
        ({"settings": {"crl_days": 10, "spare_days": 7}}, "half the life"),
        ({"settings": {"crl_days": 1}}, "Life of a CRL: it must be at least 7."),
        ({"settings": {"crl_days": 1.5}}, "Life of a CRL: it must be a whole number."),
        ({"network": SAMPLE["network"] | {"today": ""}}, "Today: this is not a date."),
        ({"network": 5}, "saved network file"),
        ({"network": {}}, "Today: Field required"),
        ({"network": SAMPLE["network"] | {"hub": "NOWHERE"}}, "not in the list of sites"),
        ({"network": SAMPLE["network"] | {"sites": SAMPLE["network"]["sites"][:3]}}, "RIDGE"),
    ],
)
def test_wrong_input_gets_an_answer_in_words(change, words):
    r = ask(**change)
    assert r.status_code == 422 and words in r.json()["error"], r.text


def test_long_input_cache_and_health():
    assert client.post("/api/plan", content=b"x" * 700_000).status_code == 413
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"
    assert client.get("/health").json() == {"status": "ok"}


def test_no_plan_for_a_random_network_lets_a_site_go_dark():
    rng = random.Random(7)
    for _ in range(60):
        raw = json.loads(json.dumps(SAMPLE["network"]))
        raw["today"] = (date(2027, 1, 11) + timedelta(days=rng.randint(0, 20))).isoformat()
        for s in raw["sites"][1:]:
            s |= {"access": rng.choice(["staffed", "tunnel", "visit"]), "lead_days": 0}
        for g in raw["gateways"]:
            g |= {"crl_by": rng.choice(["itself", "hand"]), "crl_check": rng.choice(["strict", "strict", "off"])}
        net = load(NetworkIn(**raw))
        for _ in range(8):
            spare = rng.choice([1, 3, 5, 7])
            s = Settings(
                days=rng.choice([90, 180, 365]),
                crl_days=rng.randint(max(7, 2 * spare), 90),
                certificate_days=rng.choice([30, 60, 90, 365]),
                spare_days=spare,
                ca_setup_days=rng.randint(0, 20),
            )
            got = simulate(net, plan(net, s), s)
            assert got.days_dark() == 0 and not got.blocked, (s, raw["today"])
