from fastapi.testclient import TestClient

from bench import concepts as c
from bench.api import CLAIMS, app

client = TestClient(app)


def later(key, **params):
    return client.get(f"/api/backtest/{key}", params=params).json()["scores"]["later"]


def test_plan_term_stops_holding_contracted_claims():
    off, on = later("unbundled_labs"), later("unbundled_labs", terms=1)
    assert on["wrong"] < off["wrong"]
    assert on["right"] == off["right"]


def test_trusting_modifier_59_misses_misused_ones():
    trusted = client.get("/api/backtest/unbundled_labs").json()
    strict = client.get("/api/backtest/unbundled_labs", params={"skip_59": 0}).json()
    assert len(strict["missed"]) < len(trusted["missed"])


def test_counts_add_up_for_every_concept():
    for key, concept in c.CONCEPTS.items():
        hits = c.run(CLAIMS, concept, c.defaults(concept))
        s = c.score(CLAIMS, concept, hits, {x.id for x in CLAIMS.lines})
        assert s["right"] + s["wrong"] == s["flagged"] == len(hits), key
        assert s["right"] + s["missed"] == len(CLAIMS.errors[key]), key
        assert s["flagged"] > 0, key


def test_first_draft_is_not_ready_and_a_tuned_one_is():
    assert not client.get("/api/backtest/therapy_units", params={"max_units": 4}).json()["ready"]
    assert client.get("/api/backtest/therapy_units", params={"max_units": 6, "terms": 1}).json()["ready"]


def test_spec_names_cases_that_behave_as_stated():
    text = client.get("/api/spec/duplicates").text
    hits = c.run(CLAIMS, c.CONCEPTS["duplicates"], c.defaults(c.CONCEPTS["duplicates"]))
    ids = text.split("must flag: ")[1].split("\n")[0].split(", ")
    assert len(ids) == 3
    assert all(i in hits and i in CLAIMS.errors["duplicates"] for i in ids)


def test_evidence_shows_the_whole_day():
    line = client.get("/api/backtest/unbundled_labs").json()["queue"][0]["id"]
    history = client.get("/api/evidence/unbundled_labs", params={"line": line}).json()["history"]
    assert {"80053"} < {h["code"] for h in history}


def test_wrong_input_names_the_field():
    r = client.get("/api/backtest/therapy_units", params={"max_units": "99"})
    assert r.status_code == 422 and r.json()["detail"].startswith("max_units:")
    assert client.get("/api/backtest/duplicates", params={"window": 1}).status_code == 422
    assert client.get("/api/evidence/duplicates", params={"line": "x"}).status_code == 404
    assert client.get("/api/backtest/nope").status_code == 404


def test_one_provider_stands_out():
    leads = client.get("/api/leads").json()
    assert [o["provider"] for o in leads["outliers"] if o["lead"]] == ["Clinic 03"]
    assert leads["pairs"][0]["covered"] is False
