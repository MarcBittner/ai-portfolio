"""The routes, the refusals, and the checks on model drafts."""

import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from breachdesk import actor, data, drafts, report, rules
from breachdesk.api import app

client = TestClient(app)
FOUR = {"nature": "low", "recipient": "low", "viewed": "low", "mitigated": "low"}


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Who must be told?" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_every_finding_shows_its_query_and_rows():
    timeline = client.post("/api/assess", json={}).json()["timeline"]
    for item in timeline:
        evidence = client.get(f"/api/evidence/{item['key']}").json()
        assert evidence["sql"].startswith("SELECT") and evidence["rows"] and evidence["kql"]
    assert client.get("/api/evidence/nothing").status_code == 404


def test_the_page_never_concludes_for_the_person():
    assert client.post("/api/assess", json=FOUR).json()["level"] == "breach"
    assert client.post("/api/assess", json={**FOUR, "conclude_low": True}).json()["level"] == "low"
    refused = client.post("/api/assess", json={"nature": "low", "conclude_low": True})
    assert refused.status_code == 422 and "all four" in refused.json()["detail"]


def test_encrypted_files_need_no_notice_but_the_contract_still_does():
    out = client.post("/api/assess", json={"encrypted": "all"}).json()
    assert out["level"] == "none"
    assert all([c["party"] for c in a["clocks"]] == ["contract"] for a in out["agencies"])


def test_unknown_choices_are_refused():
    assert client.post("/api/assess", json={"reader": "somebody"}).status_code == 422
    assert client.post("/api/replay", json={"steps": []}).status_code == 422
    assert client.post("/api/replay", json={"steps": ["delete_everything"]}).status_code == 422
    assert client.post("/api/draft", json={"kind": "letter"}).status_code == 422


def test_nothing_is_kept_between_visitors():
    first = client.post("/api/assess", json={}).json()["headline"]
    client.post("/api/assess", json={"download": "broke_off"})
    assert client.post("/api/assess", json={}).json()["headline"] == first


LOW = {**FOUR, "conclude_low": True}
CHOICES = [{}, LOW, {"noticed": "nine_days", "download": "broke_off"}, {"encrypted": "all"},
           {"encrypted": "larkspur"}, {"reader": "nurse"}]
AGENCY_KEYS = ["larkspur", "tamarack", "osprey"]


def written(kind, choices, agency=None):
    response = client.post("/api/draft", json={"kind": kind, "agency": agency, "choices": choices})
    assert response.status_code == 200
    return response.json()["text"]


def figures(text):
    months = "January|February|March|April|May|June|July|August|September|October|November|December"
    date = re.compile(rf"\b(?:{months}) \d{{1,2}}, \d{{4}}")
    return set(date.findall(text)) | set(re.findall(r"\d+(?:[:.]\d+)*", date.sub(" ", text)))


def findings(choices):
    facts = rules.Facts(**choices)
    assessment = report.assess(facts)
    inv = actor.investigate()
    values = [assessment["headline"], inv["start"][11:16], inv["alarm"]["TimeGenerated"][11:16], "45 CFR 164.410(c)"]
    for day in (assessment["discovered"], assessment["today"], inv["alarm"]["TimeGenerated"][:10]):
        values.append(report.day(date.fromisoformat(str(day)[:10])))
    reads = rules.scope(actor.reached_reads(), facts)["reads"]
    for a in assessment["agencies"]:
        found = drafts.files([r for r in reads if r["agency"] == a["key"]])
        values += [a["clients"], found["downloads"], found["kinds"], found["first"], found["last"]]
        values += [n for n, _ in found["paths"]]
        values += [f"{report.day(c['due'])} {c['who']} {c['note']}" for c in a["clocks"]]
    return figures(" | ".join(str(v) for v in values))


def honest(text):
    assert not re.search(r"\[|\]|___|Your (Name|Company)", text)
    assert not re.search(r"\b(we|We) (have|will|are|took)\b|\bsecured\b|\b(removed|revoked|blocked|contacted)\b", text)


@pytest.mark.parametrize("choices", CHOICES)
@pytest.mark.parametrize("agency", AGENCY_KEYS)
def test_a_letter_says_only_what_was_found(choices, agency):
    text = written("letter", choices, agency)
    honest(text)
    assert figures(text) <= findings(choices)
    assert "We tell" not in text and "We will inform" not in text
    others = [a["name"] for k, a in data.AGENCIES.items() if k not in (agency, "larkspur")]
    assert not any(name in text for name in others)
    table = next(a for a in report.assess(rules.Facts(**choices))["agencies"] if a["key"] == agency)
    clocks = {c["party"]: report.day(c["due"]) for c in table["clocks"]}
    assert f"asks for this report by {clocks.pop('contract')}" in text
    starts = {"individuals": "- You tell your", "media": "- You tell prominent media",
              "hhs": "HHS (the US health department)"}
    for party, start in starts.items():
        lines = [line for line in text.splitlines() if start in line]
        assert len(lines) == (party in clocks), (party, lines)
        assert all(clocks[party] in line for line in lines)


@pytest.mark.parametrize("choices", CHOICES)
def test_the_summary_names_who_tells_whom_as_the_table_does(choices):
    text = written("summary", choices)
    honest(text)
    assert figures(text) <= findings(choices)
    for a in report.assess(rules.Facts(**choices))["agencies"]:
        for clock in a["clocks"]:
            assert f"- {clock['who']}: {report.day(clock['due'])}" in text


def test_low_probability_is_not_called_a_breach():
    for agency in AGENCY_KEYS:
        text = written("letter", LOW, agency)
        assert "we do not treat this as a breach" in text and "You tell" not in text and "164.410(c)" not in text
    assert "risk factors" not in written("summary", LOW)
