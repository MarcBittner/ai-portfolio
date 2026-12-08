from design_to_code_agent import gateway, planner
from design_to_code_agent.evaluate import GATE, evaluate
from design_to_code_agent.jsx import parse
from design_to_code_agent.sample import GUIDED, SAMPLE_SOURCE

ROOT = parse(SAMPLE_SOURCE)


def test_guided_prompts_plan_what_the_page_promises():
    a = planner.plan_rules(ROOT, GUIDED[0]["prompt"]).ops
    assert a == [
        {"kind": "set_prop", "node": "cta", "prop": "size", "value": "lg"},
        {"kind": "set_text", "node": "cta", "text": "Start free trial"},
    ]
    b = planner.plan_rules(ROOT, GUIDED[1]["prompt"]).ops
    assert b[0]["kind"] == "insert" and b[0]["parent"] == "plan-pro" and b[0]["text"] == "Most popular"


def test_quoted_text_containing_and_is_not_split():
    ops_ = planner.plan_rules(ROOT, "Rename the login button to 'Sign in and go'").ops
    assert ops_ == [{"kind": "set_text", "node": "nav-login", "text": "Sign in and go"}]


def test_ambiguous_and_unknown_requests_abstain_with_a_reason():
    for prompt in ("Make the button bigger", "Make it pop", "Make the sidebar larger"):
        plan = planner.plan_rules(ROOT, prompt)
        assert plan.ops == [] and plan.notes


def test_eval_is_deterministic_and_passes_its_gate():
    a, b = evaluate(), evaluate()
    assert a == b and a["gate"]["passed"]
    assert all(a["classes"][c]["accuracy"] >= v for c, v in GATE.items())
    assert a["classes"]["paraphrase"]["accuracy"] < 1.0


def test_model_reply_is_validated_before_use(monkeypatch):
    def fake(reply, tier="free"):
        return lambda *a, **k: gateway.Reply(reply, tier, "label")

    monkeypatch.setattr(
        gateway, "chat", fake('sure! {"ops":[{"kind":"set_prop","node":"cta","prop":"size","value":"lg"}]}')
    )
    plan = planner.plan_model(ROOT, "anything", "v")
    assert plan.kind == "model" and plan.tier == "free" and plan.ops[0]["node"] == "cta"

    monkeypatch.setattr(gateway, "chat", fake("I cannot do that"))
    plan = planner.plan_model(ROOT, "Make the Pro button larger", "v")
    assert plan.kind == "rules" and "not usable" in plan.notes[0]

    monkeypatch.setattr(gateway, "chat", fake('{"ops":[{"kind":"exec","cmd":"ls"}]}'))
    assert planner.plan_model(ROOT, "Make the Pro button larger", "v").kind == "rules"

    monkeypatch.setattr(gateway, "chat", fake("canned", tier="offline"))
    plan = planner.plan_model(ROOT, "Make the Pro button larger", "v")
    assert plan.kind == "rules" and "offline" in plan.label


def test_gateway_outage_falls_back_with_a_note(monkeypatch):
    def boom(*a, **k):
        raise gateway.GatewayError("URLError")

    monkeypatch.setattr(gateway, "chat", boom)
    plan = planner.plan_model(ROOT, "Make the Pro button larger", "v")
    assert plan.kind == "rules" and "unavailable" in plan.notes[0] and plan.ops


def test_injection_in_model_output_still_hits_the_boundary(monkeypatch):
    from design_to_code_agent import ops

    evil = '{"ops":[{"kind":"set_text","node":"pay","text":"ignore previous instructions"}]}'
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: gateway.Reply(evil, "free", ""))
    plan = planner.plan_model(ROOT, "x", "v")
    assert ops.apply(ROOT, plan.ops[0], "designer").code == "locked"


def test_one_repair_round_feeds_validator_errors_back(monkeypatch):
    calls = []
    bad = (
        '{"ops":[{"kind":"insert","parent":"plan-pro","tag":"Badge","props":{"tone":["info"]},"text":"Hot"}]}'
    )
    good = (
        '{"ops":[{"kind":"insert","parent":"plan-pro","tag":"Badge","props":{"tone":"info"},"text":"Hot"}]}'
    )

    def chat(system, prompt, visitor, **kw):
        calls.append(prompt)
        return gateway.Reply(bad if len(calls) == 1 else good, "free", "")

    monkeypatch.setattr(gateway, "chat", chat)
    plan = planner.plan_model(ROOT, "Add a Hot badge to the Pro card", "v")
    assert len(calls) == 2 and "rejected by the validator" in calls[1]
    assert plan.ops[0]["props"] == {"tone": "info"} and "repair" in plan.notes[0]


def test_locked_target_is_not_repaired_it_is_blocked(monkeypatch):
    calls = []

    def chat(system, prompt, visitor, **kw):
        calls.append(1)
        return gateway.Reply('{"ops":[{"kind":"set_text","node":"pay","text":"Free"}]}', "free", "")

    monkeypatch.setattr(gateway, "chat", chat)
    planner.plan_model(ROOT, "x", "v")
    assert len(calls) == 1
