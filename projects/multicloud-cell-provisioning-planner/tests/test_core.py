import copy

import pytest
import yaml

from cellplan.checks import check
from cellplan.data import SCENARIOS
from cellplan.engine import ApprovalRequired, Blocked, apply, review
from cellplan.fixes import fix_all, sequence
from cellplan.model import PlanError, flatten, ops, parse, vcpus


def ids(sid):
    return {f["id"] for f in check(parse(SCENARIOS[sid].text))}


def test_diff_is_exact_for_one_cell():
    doc = parse(SCENARIOS["release-2026-12"].text)
    got = {o["path"]: (o["from"], o["to"]) for o in ops(doc.cells["aws-use1-a"], doc.changes["aws-use1-a"])}
    assert got == {"components.ingress": ("1.9.0", "1.10.0"), "replicas.ingress": (8, 4)}


def test_vcpu_numbers_are_computed_from_pools():
    doc = parse(SCENARIOS["release-2026-12"].text)
    assert vcpus(doc.cells["aws-usw2-a"]["live"]) == 320
    rev = review(SCENARIOS["release-2026-12"].text)
    cell = next(c for c in rev["cells"] if c["id"] == "aws-usw2-a")
    assert cell["vcpu"] == {"live": 320, "desired": 448, "quota": 400}
    quota = next(f for f in rev["findings"] if f["code"] == "QUOTA_EXCEEDED")
    assert "448 vCPU requested" in quota["evidence"][0]["text"] and "over by 48" in quota["evidence"][0]["text"]


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_findings_match_the_answer_key(sid):
    assert ids(sid) == set(SCENARIOS[sid].expected)


def test_blast_radius_blocks_the_oversized_wave():
    rev = review(SCENARIOS["ingress-all-at-once"].text)
    blast = [f for f in rev["findings"] if f["code"] == "BLAST_RADIUS"]
    assert len(blast) == 1 and "100% of traffic" in blast[0]["evidence"][0]["text"]
    assert rev["requested"]["waves"][0]["over_cap"] is True


def test_cap_is_inclusive():
    doc = parse(SCENARIOS["release-2026-12"].text)
    assert all(w["traffic"] <= 30 for w in review(SCENARIOS["release-2026-12"].text)["requested"]["waves"])
    assert not [f for f in check(doc) if f["code"] == "BLAST_RADIUS"]


def test_sequence_respects_cap_pairs_and_puts_staging_first():
    doc = parse(SCENARIOS["ingress-all-at-once"].text)
    waves = sequence(doc)
    assert waves[0] == ["aws-use1-stg"]
    for w in waves:
        assert sum(doc.cells[c]["traffic"] for c in w) <= 30
        assert not any(doc.cells[c]["dr_pair"] in w for c in w)
    assert sorted(c for w in waves for c in w) == sorted(doc.cells)


def test_fixes_leave_no_findings_and_each_is_verified():
    for sid in ("release-2026-12", "ingress-all-at-once"):
        doc = parse(SCENARIOS[sid].text)
        assert check(fix_all(doc, check(doc))) == []
        assert all(f["fix"]["verified"] for f in review(SCENARIOS[sid].text)["findings"])


def test_provider_fix_uses_the_clouds_own_value():
    rev = review(SCENARIOS["release-2026-12"].text)
    f = next(x for x in rev["findings"] if x["code"] == "PROVIDER_MISMATCH")
    assert "storage_class to managed-premium" in f["fix"]["summary"] and "autoscaler to cluster-autoscaler" in f["fix"]["summary"]


def test_skew_fix_steps_one_minor():
    f = next(x for x in review(SCENARIOS["release-2026-12"].text)["findings"] if x["code"] == "UPGRADE_SKEW")
    assert "upgrade to 1.28 now" in f["fix"]["summary"]


def test_downgrade_is_a_skew_finding():
    d = yaml.safe_load(SCENARIOS["capacity-nudge"].text)
    d["changes"]["aws-use1-stg"]["k8s_version"] = "1.28"
    rev = review(yaml.safe_dump(d))
    assert [f["code"] for f in rev["findings"]] == ["UPGRADE_SKEW"] and rev["proposed"]["ready"]


def test_manual_override_is_only_flagged_when_touched():
    d = yaml.safe_load(SCENARIOS["capacity-nudge"].text)
    assert "UNMANAGED_DRIFT" not in {f["code"] for f in check(parse(yaml.safe_dump(d)))}


def test_input_errors_are_named():
    base = yaml.safe_load(SCENARIOS["capacity-nudge"].text)
    cases = {
        "cloud": lambda d: d["cells"]["aws-use1-stg"].__setitem__("cloud", "ibm"),
        "dr_pair": lambda d: d["cells"]["aws-use1-a"].__setitem__("dr_pair", "gcp-euw1-a"),
        "unknown cell": lambda d: d["changes"].__setitem__("nope", {"x": 1}),
        "no wave": lambda d: d.__setitem__("rollout", {"waves": [["aws-use1-stg"]]}),
        "instance": lambda d: d["changes"]["azure-neu-a"].__setitem__("pools.general.instance", "z9.huge"),
    }
    for key, mutate in cases.items():
        d = copy.deepcopy(base)
        mutate(d)
        with pytest.raises(PlanError) as e:
            parse(yaml.safe_dump(d))
        assert key.split()[0] in str(e.value) or key == "no wave"
    with pytest.raises(PlanError):
        parse("[1, 2")


def test_flatten_paths():
    assert flatten({"a": {"b": 1}, "c": 2}) == {"a.b": 1, "c": 2}


def test_apply_needs_an_approver():
    rev = review(SCENARIOS["release-2026-12"].text)
    with pytest.raises(ApprovalRequired):
        apply(SCENARIOS["release-2026-12"].text, "proposed", "  ", rev["proposed"]["hash"])


def test_apply_of_the_requested_plan_is_blocked_even_with_approval():
    with pytest.raises(Blocked) as e:
        apply(SCENARIOS["ingress-all-at-once"].text, "requested", "Ana", "x")
    assert len(e.value.findings) == 4


def test_apply_rejects_a_stale_plan_hash():
    with pytest.raises(Blocked):
        apply(SCENARIOS["release-2026-12"].text, "proposed", "Ana", "0" * 16)


def test_apply_proposed_runs_waves_in_order_with_a_chained_audit():
    text = SCENARIOS["release-2026-12"].text
    rev = review(text)
    res = apply(text, "proposed", "Ana", rev["proposed"]["hash"])
    audit = res["audit"]
    assert res["simulated"] and audit[0]["action"] == "approve" and audit[0]["actor"] == "Ana"
    starts = [e["target"] for e in audit if e["action"] == "wave-start"]
    assert len(starts) == len(rev["proposed"]["waves"]) and starts[0].startswith("wave 1: aws-use1-stg")
    assert audit[1]["prev"] == audit[0]["hash"] and all(e["hash"] for e in audit)


def test_clean_scenario_applies_as_requested():
    text = SCENARIOS["capacity-nudge"].text
    rev = review(text)
    assert rev["findings"] == [] and rev["proposed"]["diff"] == []
    assert apply(text, "requested", "Ana", rev["proposed"]["hash"])["applied"]


def test_blocked_is_reported_before_missing_approval():
    with pytest.raises(Blocked):
        apply(SCENARIOS["ingress-all-at-once"].text, "requested", "", "x")
