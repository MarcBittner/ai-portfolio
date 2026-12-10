from datetime import date

import pytest

from heatquote import evaluate, extract, llm, pricing, schedule
from heatquote.samples import SAMPLES

BUNGALOW = {"city": "Redwood City", "sqft": 1450, "year_built": 1962, "panel_amps": 100, "ducts": "leaky", "insulation": "poor", "heat_now": "gas"}


def read(i):
    return extract.read(SAMPLES[i]["notes"])


def values(result):
    return {k: f["value"] for k, f in result["facts"].items()}


def test_guided_samples_read_with_quotes_from_the_notes():
    got = read(0)
    assert values(got) == BUNGALOW
    assert all(f["quote"] in SAMPLES[0]["notes"] for f in got["facts"].values())
    assert values(read(1))["ducts"] == "none"
    assert values(read(1))["panel_amps"] == 125


def test_incomplete_notes_block_the_quote():
    got = read(2)
    assert got["facts"]["panel_amps"]["source"] == "missing"
    with pytest.raises(pricing.MissingFacts) as e:
        pricing.quote(values(got))
    assert e.value.fields == ["panel_amps"]


def test_every_figure_adds_up_and_is_explained():
    q = pricing.quote(BUNGALOW)
    assert q["total"] == sum(line["amount"] for line in q["lines"])
    assert {"panel", "ducts", "asbestos", "rebate_gas"} <= {line["id"] for line in q["lines"]}
    assert all(line["rule"] and line["math"] for line in q["lines"])


def test_modern_panel_needs_no_upgrade():
    assert not pricing.quote({**BUNGALOW, "panel_amps": 200})["panel_upgrade"]


@pytest.mark.parametrize("bad", [{"panel_amps": 90}, {"sqft": -5}, {"ducts": "maybe"}, {"city": "Atlantis"}, {"year_built": "soon"}])
def test_out_of_range_facts_are_refused(bad):
    with pytest.raises(pricing.MissingFacts):
        pricing.quote({**BUNGALOW, **bad})


def test_model_fact_without_a_real_quote_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://example.invalid")
    reply = llm.Reply('{"panel_amps": {"value": 200, "quote": "Panel is 200 amp"}, "sqft": {"value": 2100, "quote": "2,100 sq ft"}}', "fallback", "small model")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: reply)
    got = extract.read(SAMPLES[2]["notes"])
    assert got["facts"]["panel_amps"]["source"] == "missing"
    assert got["facts"]["sqft"]["source"] == "model"
    assert got["rejected"][0]["value"] == "200"


def test_slot_respects_skills_lead_time_and_existing_bookings():
    q = pricing.quote(BUNGALOW)
    today = date(2026, 3, 2)
    slot = schedule.propose(q, today, set())
    assert slot["crew"] in ("Alder", "Cedar")
    first = date.fromisoformat(slot["days"][0])
    assert first > schedule.weekdays(today, schedule.LEAD["utility"])[-1]
    again = schedule.propose(q, today, {(slot["crew"], first)})
    assert (again["crew"], again["days"]) != (slot["crew"], slot["days"])


def test_eval_never_reads_a_wrong_value_silently():
    report = evaluate.run()
    assert report["wrong"] == 0
    assert sum(r["missed"] for r in report["rows"]) > 0


def test_no_work_is_scheduled_on_holidays():
    assert date(2026, 12, 25) not in schedule.weekdays(date(2026, 12, 18), 10)
