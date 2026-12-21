from layered_defense import core
from layered_defense.data import CAPABILITIES, LAYERS, STACKS


def test_every_capability_covers_one_layer_once():
    assert sorted(c["layer"] for c in CAPABILITIES) == sorted(LAYERS)


def test_legacy_system_without_hooks_has_no_edr_route_but_a_network_one():
    legacy = core.STACK["legacy-receivables"]
    assert core.method_for("edr", legacy)["days"] == 14
    assert core.method_for("sso-mfa", legacy)["days"] == 15
    ibmi = core.STACK["nz-collections"]
    assert core.method_for("edr", ibmi) is None


def test_rollout_marks_unreachable_stack_as_needing_wrapper():
    plan = {p["stack"]: p for p in core.rollout("edr")}
    assert plan["nz-collections"]["state"] == "needs a wrapper"
    assert plan["payments-gateway"]["state"] == "ready"
    assert plan["corp-it"]["state"] == "already in place"


def test_applying_a_control_raises_coverage_and_ignores_unreachable():
    base = core.state([])["coverage"]["pct"]
    after = core.state([{"cap": "edr", "stack": "payroll-engine"}])["coverage"]["pct"]
    assert after > base
    same = core.state([{"cap": "edr", "stack": "nz-collections"}])["coverage"]["pct"]
    assert same == base


def test_tokenization_shrinks_pci_scope():
    before = core.pci_scope(core.apply_all([]))["counts"]["in scope"]
    after = core.pci_scope(core.apply_all([{"cap": "data-protection", "stack": "legacy-receivables"}]))
    assert after["counts"]["in scope"] == before
    row = next(r for r in after["rows"] if r["stack"] == "legacy-receivables")
    assert "stores" not in row["why"]


def test_segmentation_moves_connected_systems_out_of_scope():
    s0 = core.pci_scope(core.apply_all([]))["counts"]
    assert s0["connected-to"] > 0
    steps = [{"cap": "segmentation", "stack": s["id"]} for s in STACKS]
    s1 = core.pci_scope(core.apply_all(steps))["counts"]
    assert s1["connected-to"] == 0


def test_risk_orders_card_data_ahead_of_internal():
    g = core.gaps(core.apply_all([]))
    assert g[0]["risk"] >= g[-1]["risk"]
    assert not any(x["stack"] == "corp-it" for x in g[:5])


def test_brief_names_each_regime():
    text = " ".join(core.brief([])["lines"])
    for r in ("US", "AU", "NZ"):
        assert f"{r}:" in text
