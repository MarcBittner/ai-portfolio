"""The sample package, worked out on paper before the planner existed.

Four sites have a path through EAST and one through WEST. RIDGE has only EAST, over a 1400-byte satellite circuit.
Every submitted change swaps the old suite for the new one, so a tunnel works only when both ends have changed or
neither has. A site with two paths can move across one at a time. RIDGE cannot: EAST and RIDGE would have to change
in the same instant.
"""

import copy

import pytest

from tunnelplan import service
from tunnelplan.sample import sample_package

FIXES = ["leak:HARROW-OUT", "mtu:RIDGE-IN:st0.1", "pfs:MERCER-IN"]


@pytest.fixture
def raw():
    return sample_package()


@pytest.fixture
def fixed(raw):
    return service.fix(raw, FIXES)


@pytest.fixture
def bridged(fixed):
    return service.bridge(fixed)


def by_device(result):
    return [s["device"] for s in result["plan"]["steps"]]


def test_submitted_package_has_exactly_the_three_planted_faults(raw):
    r = service.analyze(raw)
    assert r["verdict"]["call"] == "HOLD"
    assert sorted(f["id"] for f in r["findings"] if f["severity"] == "stop") == FIXES


def test_submitted_order_goes_dark_an_hour_after_a_paste_that_looked_fine(raw):
    sim = service.analyze(raw)["submitted"]
    ridge = next(lane for lane in sim["lanes"] if lane["site"] == "RIDGE")
    # EAST-OUT is pasted at minute 0 with a 3600 s child lifetime; RIDGE has no other path.
    assert ridge["segments"][0]["paths"] == 1 and ridge["segments"][0]["to"] == 60
    assert ridge["segments"][1]["paths"] == 0
    # CALDER alone is moved whole before its links die. C07 to C14 come after minute 75, when their sites are gone.
    assert {lane["site"] for lane in sim["lanes"] if any(not s["paths"] for s in lane["segments"])} == {
        "LINDEN", "HARROW", "MERCER", "RIDGE"}
    assert [p["id"] for p in sim["pastes"] if not p["applied"]] == [f"C{n:02d}" for n in range(7, 15)]
    # RIDGE-OUT's turn is minute 180, long after its only path died.
    paste = next(p for p in sim["pastes"] if p["device"] == "RIDGE-OUT")
    assert (paste["at"], paste["applied"]) == (180, False)


def test_ridge_mtu_fix_uses_the_hand_worked_size(raw):
    f = next(f for f in service.analyze(raw)["findings"] if f["id"].startswith("mtu"))
    assert "1290" in f["fix"] and "1390" in f["detail"]


def test_fixing_the_faults_still_leaves_no_safe_order(fixed):
    r = service.analyze(fixed)
    assert not [f for f in r["findings"] if f["severity"] == "stop"]
    assert r["plan"]["status"] == "none"
    assert r["verdict"]["call"] == "NO SAFE ORDER"
    # EAST-OUT and RIDGE-OUT block each other. With EAST's outer tunnels stuck, the other sites stand on WEST alone,
    # so no inner gateway can move either: WEST-OUT, four outer gateways and the null route are all that can go in.
    done = {s["device"] for s in r["plan"]["steps"]}
    assert done == {"WEST-OUT", "CALDER-OUT", "LINDEN-OUT", "HARROW-OUT", "MERCER-OUT"}
    why = {h["device"]: h["why"] for h in r["plan"]["held"]}
    assert "RIDGE has no path left" in why["EAST-OUT"] and "RIDGE has no path left" in why["RIDGE-OUT"]


def test_letting_ridge_go_dark_with_a_console_gives_an_order_without_bridging(fixed):
    fixed["settings"]["sites"]["RIDGE"] = {"may_go_dark": True, "console": True}
    r = service.analyze(fixed)
    assert r["plan"]["status"] == "complete"
    dark = {s for step in r["plan"]["steps"] for s in step["dark"]}
    assert dark == {"RIDGE"}


def test_two_paths_required_rules_out_the_one_path_order(fixed):
    fixed["settings"]["sites"]["RIDGE"] = {"may_go_dark": True, "console": True}
    fixed["settings"]["min_paths"] = 2
    assert service.analyze(fixed)["plan"]["status"] == "none"


def test_bridged_hubs_give_an_order_that_never_loses_a_path(bridged):
    bridged["settings"]["min_paths"] = 2
    r = service.analyze(bridged)
    assert r["plan"]["status"] == "complete"
    order = r["plan"]["steps"]
    assert len(order) == 19
    assert all(not s["dark"] and not s["reduced"] for s in order)
    seq = [(s["device"], s["part"]) for s in order]
    for layer in ("OUT", "IN"):
        for site in ("CALDER", "LINDEN", "HARROW", "MERCER"):
            at = seq.index((f"{site}-{layer}", None)) if layer == "IN" or site != "HARROW" else max(
                i for i, x in enumerate(seq) if x[0] == "HARROW-OUT")
            for hub in ("EAST", "WEST"):
                assert seq.index((f"{hub}-{layer}", "add")) < at < seq.index((f"{hub}-{layer}", "retire"))
    # 1390 fits through both layers only once the outer one is GCM (1382 through CBC)
    assert seq.index(("CALDER-OUT", None)) < seq.index(("CALDER-IN", None))
    assert r["final"]["weak"] == []


def test_the_window_cuts_the_plan_at_a_safe_point(bridged):
    r = service.analyze(bridged)
    p = r["plan"]
    # 4 hours of 15-minute steps
    assert r["verdict"]["call"] == "GO, STOP AFTER STEP 16"
    assert (p["fits"], len(p["steps"])) == (16, 19)
    assert p["gap"] and all("LEGACY" in g for g in p["gap"])


def test_a_failed_site_step_withholds_only_what_depends_on_it(bridged):
    steps = service.analyze(bridged)["plan"]["steps"]
    k = next(i for i, s in enumerate(steps) if s["device"] == "CALDER-OUT")
    bridged["run"] = {"done": [s["id"] for s in steps[:k]], "failed": [steps[k]["id"]]}
    r = service.analyze(bridged)
    assert r["plan"]["status"] == "partial"
    held = {(h["device"], h["part"]) for h in r["plan"]["held"]}
    assert held == {("CALDER-OUT", None), ("CALDER-IN", None), ("EAST-OUT", "retire"), ("WEST-OUT", "retire"),
                    ("EAST-IN", "retire"), ("WEST-IN", "retire")}
    assert all(not s["dark"] and not s["reduced"] for s in r["plan"]["steps"])
    assert len(r["plan"]["steps"]) == 8
    assert any("CALDER would drop from 2 paths to 1" in h["why"] for h in r["plan"]["held"])


def test_the_planner_agrees_with_checking_every_order_of_a_small_package(raw):
    """Brute force: RIDGE and the EAST hub only, bridged, every permutation."""
    from itertools import permutations

    from tunnelplan.network import Network
    from tunnelplan.planner import Planner

    p = service.bridge(service.fix(raw, ["mtu:RIDGE-IN:st0.1"]))
    keep = ("EAST-OUT", "EAST-IN", "RIDGE-OUT", "RIDGE-IN")
    p["devices"] = [d for d in p["devices"] if d["name"] in keep]
    p["changes"] = [c for c in p["changes"] if c["device"] in keep]
    net = Network(p["devices"], p["changes"], p["settings"])
    planner = Planner(net)

    def safe(order):
        mask = 0
        for i in order:
            if not planner.ready(i, mask):
                return False
            mask |= 1 << i
            if net.site_state("RIDGE", planner.stage(mask)).usable < 1:
                return False
        return True

    good = [o for o in permutations(range(len(p["changes"]))) if safe(o)]
    plan, _ = planner.search()
    # By hand: outer add, site, retire in that order; the same inside; RIDGE-IN after RIDGE-OUT is not required,
    # because 1290 bytes also need the outer layer on GCM (1270 through CBC), so it is.
    assert tuple(plan.order) in good and 0 < len(good) < 720


def test_nat_on_a_circuit_takes_eight_bytes_and_breaks_1390(fixed):
    fixed["settings"]["sites"]["CALDER"] = {"nat": True}
    ids = [f["id"] for f in service.analyze(fixed)["findings"] if f["severity"] == "stop"]
    assert ids == ["mtu:CALDER-IN:st0.1", "mtu:CALDER-IN:st0.2"]


def test_inner_traffic_with_one_layer_is_never_an_accepted_state(raw):
    """HARROW may go dark, but its default route would send inner packets out with one layer."""
    p = service.fix(raw, ["mtu:RIDGE-IN:st0.1", "pfs:MERCER-IN"])
    for s in ("HARROW", "RIDGE"):
        p["settings"]["sites"][s] = {"may_go_dark": True, "console": True}
    r = service.analyze(p)
    assert r["plan"]["status"] == "none"
    assert any("one layer" in h["why"] for h in r["plan"]["held"])


def test_same_vendor_on_both_layers_is_reported(raw):
    d = next(d for d in raw["devices"] if d["name"] == "CALDER-IN")
    d["config"] = next(x for x in raw["devices"] if x["name"] == "CALDER-OUT")["config"]
    assert any(f["id"] == "vendor:CALDER" for f in service.analyze(raw)["findings"])


def test_a_hub_edit_in_place_cannot_be_bridged(fixed):
    c = next(c for c in fixed["changes"] if c["device"] == "EAST-OUT")
    c["text"] = "crypto ikev2 proposal LEGACY-IKE\n encryption aes-gcm-256\n prf sha384\n group 20\n"
    with pytest.raises(service.PackageError, match="edits LEGACY-IKE in place"):
        service.bridge(fixed)


def test_analysis_leaves_the_package_alone(raw):
    before = copy.deepcopy(raw)
    service.analyze(raw)
    service.bridge(raw)
    service.fix(raw, FIXES)
    assert raw == before


def test_a_site_that_was_already_broken_is_not_counted_as_an_outage(fixed):
    fixed["settings"]["sites"]["CALDER"] = {"nat": True}
    r = service.analyze(fixed)
    # 1500 - 60 - 8 leaves 1422 through CBC, then 1358 through both layers: under today's 1360.
    assert "down:CALDER" in [f["id"] for f in r["findings"]]
    assert "CALDER first" not in r["verdict"]["text"]


def test_a_search_that_is_cut_short_says_so(bridged, monkeypatch):
    from tunnelplan import planner

    monkeypatch.setattr(planner.Planner.__init__, "__defaults__", ((), 3))
    r = service.analyze(bridged)
    assert (r["plan"]["status"], r["verdict"]["call"]) == ("unproven", "NOT PROVEN")
