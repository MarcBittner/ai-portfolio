import xml.etree.ElementTree as ET

import pytest

from bpmndesk import bpmn, diagnose, engine, evaluate, narrate
from bpmndesk.cases import CASES, SAMPLES
from bpmndesk.parse import parse


def graph(key="claim"):
    return bpmn.build_graph(parse(SAMPLES[key]))


def test_claim_parses_to_valid_bpmn():
    g = graph()
    assert bpmn.validate(g) == []
    xml = bpmn.to_xml(g, "claim")
    root = ET.fromstring(xml)
    assert root.tag.endswith("definitions")
    assert "zeebe:taskDefinition" in xml and "= claim_amount &gt; 5000" in xml
    assert 'default="' in xml


def test_vague_condition_is_rejected_not_guessed():
    m = parse(SAMPLES["vague"])
    assert any("machine-readable" in e for e in m.errors)


def test_validate_catches_unreachable_and_deadend():
    g = graph()
    g.node("orphan", "X", "user")
    errs = bpmn.validate(g)
    assert any("unreachable" in e for e in errs) and any("dead end" in e for e in errs)


def test_happy_path_and_branching():
    g = graph()
    small = engine.run(g, CASES["small"], engine.default_config(), "none")
    large = engine.run(g, CASES["large"], engine.default_config(), "none")
    assert small["status"] == large["status"] == "completed"
    assert "t21" in large["trail"] and "t22" in small["trail"]


@pytest.mark.parametrize("fault,kind", [("date_format", "schema_mismatch"), ("soft_error", "soft_error_200"),
                                        ("slow", "timeout_no_retry"), ("auth_expired", "auth_expired")])
def test_fault_diagnose_patch_rerun(fault, kind):
    g = graph()
    cfg = engine.default_config()
    r = engine.run(g, CASES["small"], cfg, fault)
    assert r["status"] == "incident"
    assert diagnose.classify("\n".join(r["log"])) == kind
    cfg.update(diagnose.propose(kind, cfg)["patch"])
    assert engine.run(g, CASES["small"], cfg, fault)["status"] == "completed"


def test_narration_rejects_invented_numbers():
    assert narrate.validate("It takes 4 tasks", '{"tasks": 4}') is None
    assert "numbers" in narrate.validate("It takes 99 tasks", '{"tasks": 4}')


def test_eval_gates():
    gen = evaluate.generation()
    assert gen["passed"] == gen["total"]
    inc = evaluate.incidents()
    assert inc["correct"] == inc["total"]
    assert all(f["incident"] is (f["fault"] != "none") and f["after_patch"] == "completed" for f in inc["patch_reruns"])


def test_facts_name_where_each_branch_goes():
    m = parse("A claim is received. If the claim amount is above 5000, an adjuster reviews the claim. Pay the claim.")
    (gw,) = bpmn.facts(bpmn.build_graph(m))["gateways"]
    assert "claim_amount > 5000 go to An adjuster reviews the claim" in gw and "otherwise go to" in gw
