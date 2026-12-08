from design_to_code_agent import planner
from design_to_code_agent.workspace import Workspace


def test_tampering_with_the_audit_log_is_detected():
    ws = Workspace()
    prop = ws.propose(
        "Make the Pro button larger", "designer", planner.plan_rules(ws.root, "Make the Pro button larger")
    )
    ws.decide(prop, [0])
    assert ws.verify_chain()
    ws.audit[0]["prompt"] = "something else"
    assert not ws.verify_chain()
