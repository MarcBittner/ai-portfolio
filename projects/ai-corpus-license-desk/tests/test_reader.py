"""Letters read by hand first; the expected terms are what a careful person would write down."""
import json
import time

import httpx
import pytest

from licensedesk import reader

BLOCKS = [
    {"id": "qmr-new", "collection": "Quantum Materials Record", "years": "2024-2026"},
    {"id": "qmr-old", "collection": "Quantum Materials Record", "years": "1998-2023"},
    {"id": "lfl", "collection": "Lattice and Field Letters", "years": "1998-2026"},
    {"id": "lfl-oa", "collection": "Lattice and Field Letters, open access", "years": "2014-2026"},
    {"id": "archive", "collection": "Scanned back archive", "years": "1931-1977"},
]
LETTER = """Dear publisher,
Bluefin Research would like to license Quantum Materials Record to train our foundation models and any successor models.
We offer a one-time fee of $1.2 million for a term of four years. The license would be exclusive.
We will store a full copy in our cloud. We cannot offer audit rights. Please reply within 6 weeks."""


def values(result):
    return {k: f["value"] for k, f in result["fields"].items()}


def test_a_letter_becomes_terms():
    v = values(reader.by_rules(LETTER, BLOCKS))
    assert v["buyer"] == "Bluefin Research"
    assert v["uses"] == ["training"]
    assert v["blocks"] == ["qmr-new", "qmr-old"]
    assert v["fee"] == 1_200_000 and v["years"] == 4 and v["deadline_weeks"] == 6
    assert v["exclusive"] and v["any_model"] and v["bulk"]
    assert v["audit"] is False


def test_silence_is_read_against_the_publisher():
    r = reader.by_rules("We want to use your journals.", BLOCKS)
    v = values(r)
    assert v["uses"] == ["research", "rag", "training", "resale"]
    assert v["blocks"] == [b["id"] for b in BLOCKS]
    assert v["keep_copy"] and v["any_model"] and v["bulk"] and v["figures"] and v["commercial"]
    assert not (v["audit"] or v["named_hosts"] or v["usage_reports"] or v["corrections"] or v["credit"])
    assert v["fee"] == 0
    assert v["exclusive"] is False  # nobody gets exclusivity by not asking for it
    assert all(f["quote"] == "" for k, f in r["fields"].items() if k != "blocks")


@pytest.mark.parametrize("sentence, field, expected", [
    ("We will not use the articles for training. Retrieval-augmented generation only.", "uses", ["rag"]),
    ("The license is non-exclusive.", "exclusive", False),
    ("The license is not exclusive.", "exclusive", False),
    ("You may audit our use once a year.", "audit", True),
    ("We do not accept audits.", "audit", False),
    ("All copies are deleted when the term ends.", "keep_copy", False),
    ("We retain the articles after the term.", "keep_copy", True),
    ("We will not delete the articles.", "keep_copy", True),
    ("Text only, without figures.", "figures", False),
    ("Each answer cites the article and links to it.", "credit", True),
    ("Answers appear without citation.", "credit", False),
    ("Training is limited to one named model.", "any_model", False),
    ("Access is through your API.", "bulk", False),
    ("We send monthly usage reports.", "usage_reports", True),
    ("We apply retractions within ten days.", "corrections", True),
    ("Our hosting providers are named in Annex B.", "named_hosts", True),
    ("We are a non-profit university.", "commercial", False),
    ("We offer $250,000 per year for 3 years.", "fee", 750_000),
    ("We offer USD 90k for two years.", "fee", 90_000),
    ("Your society has $40 million in revenue. We offer $90,000.", "fee", 90_000),
    ("For internal research by our own staff.", "uses", ["research"]),
    ("We offer $2 million upfront and $500,000 a year for 3 years.", "fee", 2_000_000),
    ("We offer a yearly fee of $200,000 for 3 years.", "fee", 600_000),
    ("We will neither resell nor redistribute the articles; we train only.", "uses", ["training"]),
    ("We may sublicense derived datasets to our customers.", "uses", ["resale"]),
])
def test_single_sentences(sentence, field, expected):
    assert values(reader.by_rules(sentence, BLOCKS))[field] == expected


def test_a_plain_journal_name_does_not_pull_in_its_longer_namesake():
    v = values(reader.by_rules("We want Lattice and Field Letters for retrieval.", BLOCKS))
    assert v["blocks"] == ["lfl", "lfl-oa"]  # both carry the name, so both are asked for
    v = values(reader.by_rules("We want Lattice and Field Letters, open access, for retrieval.", BLOCKS))
    assert v["blocks"] == ["lfl-oa"]


def test_each_stated_field_carries_its_quote():
    r = reader.by_rules(LETTER, BLOCKS)
    for name in ("fee", "years", "exclusive", "audit", "uses"):
        assert r["fields"][name]["quote"] and r["fields"][name]["quote"] in LETTER


def answer(fields):
    return lambda text, blocks: ({"fields": fields}, "stub model")


def test_model_values_need_a_quote_that_is_in_the_letter():
    r = reader.read(LETTER, BLOCKS, ask=answer({
        "audit": {"value": True, "quote": "You may audit us twice a year."},
        "usage_reports": {"value": True, "quote": ""},
    }))
    assert values(r)["audit"] is False
    assert values(r)["usage_reports"] is False
    assert len(r["rejected"]) == 2


def test_model_cannot_soften_a_term_with_a_real_but_unrelated_quote():
    r = reader.read(LETTER, BLOCKS, ask=answer({
        "exclusive": {"value": False, "quote": "Dear publisher,"},
        "audit": {"value": True, "quote": "We cannot offer audit rights."},
        "keep_copy": {"value": False, "quote": "We will store a full copy in our cloud."},
    }))
    v = values(r)
    assert v["exclusive"] is True and v["audit"] is False and v["keep_copy"] is True
    assert len(r["rejected"]) == 2
    # The letter says nothing the rules can read about keeping copies, so a person decides.
    assert set(r["suggested"]) == {"keep_copy"}


def test_model_can_find_a_use_the_rules_missed_but_not_remove_one():
    text = "We will fold your papers into the weights of our system. We also want retrieval."
    r = reader.read(text, BLOCKS, ask=answer({
        "uses": {"value": ["training"], "quote": "We will fold your papers into the weights of our system."}}))
    assert values(r)["uses"] == ["rag", "training"]


def test_a_model_fee_must_be_a_figure_in_its_quote():
    quote = "We offer a one-time fee of $1.2 million for a term of four years."
    assert values(reader.read(LETTER, BLOCKS, ask=answer({"fee": {"value": 12_000_000, "quote": quote}})))["fee"] == 1_200_000
    text = "The consideration shall be one million two hundred thousand dollars."
    r = reader.read(text, BLOCKS, ask=answer({"fee": {"value": 1_200_000, "quote": text}}))
    assert values(r)["fee"] == 0 and r["rejected"]


@pytest.mark.parametrize("bad", [None, [], {"fields": []}, {"fields": {"fee": 3, "uses": {"value": "all", "quote": 1}}},
                                 {"fields": {"fee": {"value": True, "quote": LETTER}, "nonsense": {"value": 1}}}])
def test_a_malformed_model_answer_leaves_the_rules_reading(bad):
    r = reader.read(LETTER, BLOCKS, ask=lambda t, b: (bad, "stub"))
    assert values(r) == values(reader.by_rules(LETTER, BLOCKS))


def test_two_amounts_are_pointed_out():
    r = reader.by_rules("We offer $500,000 at signing. We also pay $200,000 on delivery.", BLOCKS)
    assert r["fields"]["fee"]["value"] == 500_000
    assert any("more than one amount" in f for f in r["flags"])


@pytest.mark.parametrize("text", ["We offer €2 million for three years.", "We pay GBP 90,000 in total."])
def test_another_currency_is_pointed_out_and_not_converted(text):
    r = reader.by_rules(text, BLOCKS)
    assert r["fields"]["fee"]["value"] == 0
    assert any("other than US dollars" in f for f in r["flags"])


@pytest.mark.parametrize("text, uses", [
    ("We want to train our model but will not resell it.", ["training"]),
    ("We will train models and will not resell data.", ["training"]),
    ("Use is not limited to training.", ["training"]),
    ("Training is excluded. We need retrieval.", ["rag"]),
    ("We will not train on the articles.", ["research", "rag", "resale"]),
])
def test_what_a_no_applies_to(text, uses):
    assert values(reader.by_rules(text, BLOCKS))["uses"] == uses


def test_a_block_can_be_left_out():
    v = values(reader.by_rules("We want your entire archive, excluding Quantum Materials Record.", BLOCKS))
    assert v["blocks"] == ["lfl", "lfl-oa", "archive"]


def test_no_gateway_and_dead_gateway_both_fall_back(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert reader.read(LETTER, BLOCKS)["source"] == "rules"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = reader.read(LETTER, BLOCKS)
    assert r["source"] == "rules" and "did not answer" in r["note"]


def test_the_gateway_answer_is_used_and_labelled(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test/")
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        content = "```json\n" + json.dumps({"fields": {"years": {"value": 4, "quote": "for a term of four years"}}}) + "\n```"
        return httpx.Response(200, json={"model": "small-model", "choices": [{"message": {"content": content}}]})

    monkeypatch.setattr(reader, "client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    r = reader.read(LETTER, BLOCKS)
    assert seen["url"] == "http://gateway.test/v1/chat/completions"
    assert r["source"] == "model" and "small-model" in r["note"]
    assert r["fields"]["years"]["value"] == 4


@pytest.mark.parametrize("word", ["rag ", "not train, ", "$1 fee ", "A ", "Lattice and Field Letters ", "three years for "])
def test_a_hostile_letter_is_read_quickly(word):
    start = time.monotonic()
    reader.by_rules((word * 20_000)[:20_000], BLOCKS)
    assert time.monotonic() - start < 2
