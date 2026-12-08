import yaml

from agent_arch_review.assess import assess, literal_secrets, trace_stats
from agent_arch_review.data import (
    CUSTOMERS,
    get_customer,
    good_agent,
    good_infra,
    good_values,
    make_traces,
)
from agent_arch_review.evaluate import run
from agent_arch_review.plan import build_plan, generate, validate


def _clean():
    return {"id": "x", "values": good_values("x"), "infra": good_infra(), "agent": good_agent(),
            "traces": make_traces(1), "notes": []}


def test_clean_customer_scores_100_and_is_ready():
    c = _clean()
    assert assess(c["values"], c["infra"], c["agent"], c["traces"])["score"] == 100
    g = generate(c)
    assert g["status"] == "ready" and g["yaml"]


def test_generated_yaml_is_what_the_validator_checked():
    g = generate(get_customer("harborline"))
    assert validate(get_customer("harborline"), yaml.safe_load(g["yaml"]))["ready"]


def test_single_zone_cluster_blocks_and_withholds_artifact():
    g = generate(get_customer("ridgeview"))
    codes = {b["code"] for b in g["validation"]["blockers"]}
    assert g["status"] == "blocked" and g["yaml"] is None
    assert "INF-ZONES" in codes
    zone = next(b for b in g["validation"]["blockers"] if b["code"] == "INF-ZONES")
    assert "google_container_node_pool" in zone["fix"]


def test_ridgeview_thread_loss_is_traced_to_memory_checkpointer():
    c = get_customer("ridgeview")
    ck = next(r for r in build_plan(c)["checks"] if r["id"] == "AGT-CKPT")
    assert not ck["passed"] and "thread_not_found" in ck["detail"]
    assert any(e.startswith("trace span t-") for e in ck["evidence"])


def test_literal_secret_is_found_removed_and_flagged_for_rotation():
    c = get_customer("ridgeview")
    assert literal_secrets(c["values"]) == ["OPENAI_API_KEY"]
    g = generate(c)
    assert g["rotate"] == ["OPENAI_API_KEY"]
    assert "sk-example" not in g["draft_yaml"]


def test_failing_trace_check_without_gate_blocks_validation():
    c = get_customer("harborline")
    v = c["values"]
    v["ci"]["evalGates"] = []
    res = validate(c, v)
    assert not res["ready"]
    assert {b["code"] for b in res["blockers"]} >= {"AGT-TOOL-ERR"}


def test_every_task_has_owner_gate_and_sources():
    for c in CUSTOMERS.values():
        for t in build_plan(c)["tasks"]:
            assert t["owner"] and t["eval_gate"] and t["sources"] is not None


def test_risks_carry_sources():
    for c in CUSTOMERS.values():
        assert all(r["sources"] for r in build_plan(c)["risks"])


def test_trace_stats_counts():
    s = trace_stats(make_traces(3, tool_err=0.5, handled=False))
    assert 0.3 < s["unhandled_tool_error_rate"] < 0.7


def test_hand_labels_match_rubric_on_all_customers():
    for c in CUSTOMERS.values():
        found = sorted(t["check"] for t in build_plan(c)["tasks"])
        assert found == c["labels"]["defects"], c["id"]


def test_eval_reproduces_and_passes_gate():
    a, b = run(), run()
    assert a == b
    assert a["gate_passed"] and a["decision_accuracy"] == 1.0 and not a["wrong"]
