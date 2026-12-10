import json
import os
from datetime import date

import django
import pytest

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "partnercfg.settings")
django.setup()

from django.test import Client  # noqa: E402

from partnercfg import engine, mapping, views  # noqa: E402

AS_OF = views.AS_OF


def load(name):
    filename = views.PARTNERS[name][1]
    return (views.DATA / "partners" / f"{name}.yaml").read_text(), (views.DATA / "files" / filename).read_text()


@pytest.mark.parametrize("name,members,rejects", [("northfield", 7, 1), ("harbor", 6, 1), ("bluepeak", 4, 0)])
def test_each_partner_runs_on_config_alone(name, members, rejects):
    r = engine.run(*load(name), AS_OF)
    assert r["errors"] == []
    assert (len(r["members"]), len(r["rejects"])) == (members, rejects)
    assert r["can_activate"]


def test_eligibility_reasons_are_named():
    r = engine.run(*load("harbor"), AS_OF)
    by_id = {m["id"]: m for m in r["members"]}
    assert by_id["H-79"]["products"]["accident_illness"] == ["not sold in WA"]
    assert by_id["H-77"]["products"]["accident_illness"] == []
    assert by_id["H-77"]["group"] == "Lakeside Clinic / Nursing"


def test_changing_config_changes_the_decision_without_code():
    cfg, data = load("harbor")
    r = engine.run(cfg.replace("exclude_states: [WA]", "exclude_states: []"), data, AS_OF)
    assert {m["id"]: m for m in r["members"]}["H-79"]["products"]["accident_illness"] == []


def test_renewal_cadence():
    assert engine.next_renewal({"cadence": "monthly"}, date(2026, 12, 15)) == date(2027, 1, 1)
    assert engine.next_renewal({"cadence": "annual", "month": 7}, date(2026, 7, 1)) == date(2027, 7, 1)
    assert engine.next_renewal({"cadence": "annual", "month": 9}, date(2026, 7, 1)) == date(2026, 9, 1)


@pytest.mark.parametrize("text", [
    "", "[]", "a: [", "partner: x\nfile: 3", "partner: x\neligibility: {wellness: 1}",
    "partner: x\ngroup: {levels: 4}\nfields: []", "1: 2\nfoo: bar",
])
def test_bad_config_is_refused_not_crashed(text):
    r = engine.run(text, "a,b\n1,2", AS_OF)
    assert r["errors"] and not r["can_activate"]


def test_typo_in_a_rule_is_refused():
    cfg, data = load("northfield")
    r = engine.run(cfg.replace("max_pet_age", "max_age"), data, AS_OF)
    assert r["errors"] == ["eligibility.accident_illness.max_age: unknown rule"]


def test_wrong_file_for_config_cannot_activate():
    r = engine.run(load("northfield")[0], load("harbor")[1], AS_OF)
    assert not r["can_activate"]


def test_gate_passes_v2_and_blocks_v3():
    v1, v2, v3 = (mapping.score(v) for v in ("v1", "v2", "v3"))
    assert mapping.gate(v2, v1) == []
    assert v3["critical"] and mapping.gate(v3, v1)
    assert v2["correct"] > v1["correct"]


def test_author_cannot_approve_and_promotion_is_logged():
    c = Client(headers={"x-visitor-id": "t1"})

    def promote(version, approver):
        return c.post("/api/promote", json.dumps({"version": version, "approver": approver}),
                      content_type="application/json").json()

    assert promote("v2", "priya")["log"][-1]["result"] == "refused"
    assert promote("v3", "lee")["log"][-1]["result"] == "refused"
    board = promote("v2", "lee")
    assert board["log"][-1]["result"] == "promoted"
    assert [v["id"] for v in board["versions"] if v["live"]] == ["v2"]


def test_new_partner_goes_live_after_promoting_the_better_prompt(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = Client(headers={"x-visitor-id": "t2"})
    data = load_cedar()
    c.post("/api/promote", json.dumps({"version": "v2", "approver": "lee"}), content_type="application/json")
    draft = c.post("/api/propose", json.dumps({"file": data}), content_type="application/json").json()
    assert draft["fields"]["hire_date"]["column"] == "Date Hired"
    r = engine.run(draft["config"], data, AS_OF)
    assert r["errors"] == [] and r["can_activate"]


def load_cedar():
    return (views.DATA / "files" / "cedar.txt").read_text()


def test_model_pick_that_the_values_contradict_is_refused(monkeypatch):
    answer = {"text": '{"hire_date": "Pet Status", "state": "Nope", "pet_age": "Age Yrs"}', "tier": "t",
              "label": "stub", "error": None}
    monkeypatch.setattr(mapping.llm, "chat", lambda *a: answer)
    columns = views._columns(load_cedar())
    p = mapping.propose("v2", columns, "x", True)
    assert p["fields"]["pet_age"] == {"column": "Age Yrs", "by": "model"}
    assert p["fields"]["hire_date"] == {"column": "Date Hired", "by": "rules"}
    assert len(p["refused"]) == 2


def test_pages():
    c = Client()
    assert c.get("/health").json() == {"ok": True}
    assert b"Partner onboarding" in c.get("/").content
    assert len(c.get("/api/partners").json()["partners"]) == 4
