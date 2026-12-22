from datetime import date, timedelta

from rxdesk import note
from rxdesk.rules import check, daily_mme

TODAY = date(2026, 1, 31)
RX = {"drug": "oxycodone", "drug_class": "opioid", "strength_mg": 10.0, "quantity": 90, "days_supply": 30}


def fill(i=1, drug="oxycodone", cls="opioid", ago=10, days=30, mg=10.0, qty=60, prescriber="A", pharmacy="P"):
    return {"id": i, "drug": drug, "drug_class": cls, "strength_mg": mg, "quantity": qty, "days_supply": days,
            "filled": TODAY - timedelta(days=ago), "prescriber": prescriber, "pharmacy": pharmacy, "source": "s"}


def codes(result):
    return [f["code"] for f in result["findings"]]


def test_mme_uses_cdc_factors():
    assert daily_mme("oxycodone", 10, 120, 30) == 60
    assert daily_mme("tramadol", 50, 90, 30) == 30


def test_clean_history_is_clear():
    assert check(RX, [], TODAY)["status"] == "clear"


def test_opioid_with_active_benzodiazepine_is_high():
    result = check(RX, [fill(drug="alprazolam", cls="benzodiazepine")], TODAY)
    assert result["status"] == "high" and "overlap" in codes(result)


def test_expired_benzodiazepine_does_not_count():
    assert check(RX, [fill(drug="alprazolam", cls="benzodiazepine", ago=40)], TODAY)["status"] == "clear"


def test_early_refill_and_same_drug_not_double_counted():
    result = check(RX, [fill(ago=10)], TODAY)
    assert codes(result) == ["early"] and result["mme"] == 45


def test_dose_adds_other_active_opioids():
    result = check(RX, [fill(drug="morphine", mg=30.0, qty=60)], TODAY)
    assert result["mme"] == 105 and result["findings"][0]["level"] == "high"


def test_three_prescribers():
    fills = [fill(i, ago=60 + i, prescriber=p) for i, p in enumerate("ABC")]
    assert "prescribers" in codes(check(RX, fills, TODAY))


def data():
    fills = [fill(1, drug="alprazolam", cls="benzodiazepine", mg=1.0)]
    return note.facts(RX, fills, check(RX, fills, TODAY))


def test_template_draft_passes_the_check():
    d = data()
    assert all(s["ok"] for s in note.verify(note.template_draft(d), d))


def test_unsupported_sentences_are_refused():
    cases = [("The patient filled fentanyl.", ["F1"]), ("The patient takes alprazolam 2 mg.", ["F1"]),
             ("All is well.", []), ("All is well.", ["F99"])]
    assert not any(s["ok"] for s in note.verify([{"text": t, "cites": c} for t, c in cases], data()))


def test_model_is_not_sent_identity():
    text = str(note.facts({**RX, "patient": "Harold Vance", "born": TODAY}, [fill()], {"findings": []}))
    assert "Harold" not in text and "born" not in text


def test_model_reply_is_parsed():
    import httpx

    def reply(request):
        assert request.headers["x-api-key"] == "k"
        return httpx.Response(200, json={"content": [{"type": "text", "text": 'Note: [{"text":"a","cites":["RX"]}]'}]})

    client = httpx.Client(transport=httpx.MockTransport(reply))
    assert note.model_draft(data(), "k", client) == [{"text": "a", "cites": ["RX"]}]
