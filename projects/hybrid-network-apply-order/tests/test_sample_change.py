"""The sample change, worked out by hand.

Terraform is given two plans and the firewall has one change. Four changes move cloud-to-cloud traffic:
  conn   Azure connection to AWS made        3 min   from here Azure MAY send by the direct tunnel
  trim   AWS prefix taken off the old one    2 min   from here Azure MUST send by the direct tunnel
  route  transit gateway route replaced      1 min   from here AWS sends by the direct tunnel
Two minutes pass between steps. TCP that crosses the datacentre firewall one way only is dropped.

As written, best is conn, trim, route. Booking is down from the end of conn to the end of route:
(2 + 2) + (2 + 1) = 7. DNS is UDP and a firewall rule lets the lone reply through, so it only loses the
minute in which the old route is deleted and the new one is not there.
"""

import pytest

from applyorder.model import build
from applyorder.order import live, solve, why_here
from applyorder.plan import InputError
from applyorder.report import phases
from applyorder.sample import load

CONN = "azure:azurerm_virtual_network_gateway_connection.aws"
TRIM = "azure:azurerm_local_network_gateway.dc"
ROUTE = "aws:aws_ec2_transit_gateway_route.to_azure"
VPN = "aws:aws_vpn_connection.azure"
ASSOC = "aws:aws_ec2_transit_gateway_route_table_association.azure"
BRANCH = "aws:aws_vpn_connection.branch"
SG_NEW = "aws:aws_vpc_security_group_ingress_rule.sql_from_booking"
SG_OLD = "aws:aws_vpc_security_group_ingress_rule.sql_from_private"
FIREWALL = "site:1"
BYPASS = "bypass:10.20.0.0/16|10.30.0.0/16"
SPLIT = f"split:{ROUTE}"


def model(edits=(), **changes):
    plans, site = load()
    for old, new in changes.get("site", []):
        assert old in site
        site = site.replace(old, new)
    return build({**plans, **changes.get("plans", {})}, site, list(edits))


def down(result):
    return {name: minutes for name, minutes in result.down.items() if minutes}


def test_everything_works_before_and_after():
    m = model()
    assert all(r.up for r in m.states(m.start))
    assert all(r.up for r in m.states(m.end))


def test_no_order_of_the_plans_as_written_is_clean():
    best = solve(model())
    assert down(best) == {"Booking app to SQL": 7, "Reports to booking API": 7, "Booking app to DNS": 1}
    order = [i for i in best.ids if i in (CONN, TRIM, ROUTE)]
    assert order == [CONN, TRIM, ROUTE]


@pytest.mark.parametrize(
    "edits, booking, dns",
    [([], 7, 1), ([SPLIT], 7, 0), ([BYPASS], 1, 1), ([SPLIT, BYPASS], 0, 0)],
)
def test_what_each_edit_buys(edits, booking, dns):
    got = solve(model(edits)).down
    assert (got["Booking app to SQL"], got["Booking app to DNS"]) == (booking, dns)


def test_the_edits_offered_are_the_two_that_matter():
    m = model()
    assert {e.id for e in m.edits()} == {SPLIT, BYPASS}


def test_order_respects_every_constraint():
    best = solve(model([SPLIT, BYPASS]))
    at = {i: n for n, i in enumerate(best.ids)}
    low, high = ROUTE + "_low", ROUTE + "_high"
    for first, then in [
        ("aws:aws_customer_gateway.azure", VPN),
        (VPN, ASSOC),
        (VPN, "azure:azurerm_local_network_gateway.aws"),
        (ASSOC, CONN),
        (BYPASS + ":on", CONN),
        (CONN, TRIM),
        (CONN, low),
        (low, ROUTE),
        (low, BYPASS + ":off"),
        (TRIM, BYPASS + ":off"),
        (TRIM, FIREWALL),
        (SG_NEW, SG_OLD),
        ("aws:aws_ec2_transit_gateway_route.to_branch", BRANCH),
        (BRANCH, "aws:aws_customer_gateway.branch"),
    ]:
        assert at[first] < at[then], (first, then)
    assert high in at
    assert len(set(best.ids)) == len(best.ids) == len(model([SPLIT, BYPASS]).changes)


def test_the_step_with_no_way_back_is_as_late_as_it_can_be():
    best = solve(model([SPLIT, BYPASS]))
    after = best.ids[best.ids.index(BRANCH) + 1 :]
    assert after == ["aws:aws_customer_gateway.branch"]


def test_doing_all_of_aws_first_is_worse():
    """Even at its best: the route loses a minute, then waits for the gateway (2 + 2), conn (2 + 3) and trim (2 + 2)."""
    as_usual = solve(model(), one_at_a_time=True)
    assert as_usual.down["Booking app to SQL"] == 14
    # DNS survives the firewall once conn exists.
    assert as_usual.down["Booking app to DNS"] == 10
    order = [i for i in as_usual.ids if i in (ROUTE, CONN, TRIM, FIREWALL)]
    assert order == [ROUTE, CONN, TRIM, FIREWALL]


def test_the_reason_names_the_firewall_and_both_paths():
    m = model()
    state = m.after_steps([VPN, ASSOC, CONN, TRIM])
    booking = m.trace("Booking app to SQL", state)
    assert not booking.up and booking.code == "one_way"
    assert "Datacentre" not in [h.where for h in booking.forward] and "Datacentre firewall" in [h.where for h in booking.back]
    assert m.trace("Booking app to DNS", state).up


def test_half_replaced_route_drops_dns_too():
    m = model()
    state = m.after_steps([VPN, ASSOC, CONN, TRIM], half=ROUTE)
    dns = m.trace("Booking app to DNS", state)
    assert dns.code == "no_route" and "10.30.0.0/16" not in dns.reason and "10.30.1.10" in dns.reason


def test_a_flow_the_end_state_breaks_is_caught():
    m = model(site=[("flows:  ", "flows:\n  - {name: Finance to SQL, from: 10.10.8.40, to: 10.20.2.20, port: 1433, allowed: 5}\n#")])
    assert m.trace("Finance to SQL", m.start).up
    end = m.trace("Finance to SQL", m.end)
    assert not end.up and end.code == "denied" and "aws_security_group.sql" in end.reason


def test_failed_halfway_with_traffic_down_goes_back():
    m = model()
    done = [i for i in solve(m).ids]
    done = done[: done.index(ROUTE)]
    now = live(m, done, failed=ROUTE)
    assert set(now.down_now) == {"Booking app to SQL", "Reports to booking API", "Booking app to DNS"}
    assert now.advice == "back"
    # Put the route back (2 + 1), then undo trim (2 + 2) and conn (2 + 3), in the cheaper order.
    assert now.back.ids[0] == ROUTE and set(now.back.ids) == {ROUTE, TRIM, CONN}
    assert now.back.down["Booking app to SQL"] == 12
    assert all(r.up for r in now.back.final)


def test_failed_with_nothing_down_is_a_safe_place_to_stop():
    m = model([SPLIT, BYPASS])
    ids = solve(m).ids
    now = live(m, ids[: ids.index(CONN)], failed=CONN)
    assert now.down_now == [] and now.advice == "hold"


def test_going_back_leaves_what_cannot_be_put_back():
    m = model()
    first = [i for i in solve(m).ids if "branch" in i]
    now = live(m, first + [VPN, "aws:aws_customer_gateway.azure"][::-1] + [ASSOC], failed=ROUTE)
    assert BRANCH not in now.back.ids and now.stays == [BRANCH]


def test_the_plan_recut_by_terraform_gives_the_same_answer_as_the_edit():
    """aws-split.json was made by Terraform from the edited files, not by this app."""
    plans, site = load()
    recut = build({"aws": load("aws-split")[0]["aws-split"], "azure": plans["azure"]}, site, [BYPASS])
    ours = solve(model([SPLIT, BYPASS]))
    theirs = solve(recut)
    assert theirs.down == ours.down and sum(theirs.down.values()) == 0
    assert sorted(theirs.ids) == sorted(ours.ids)


HIGH = ROUTE + "_high"


@pytest.mark.parametrize("edits", [[SPLIT], [SPLIT, BYPASS]])
def test_the_half_no_listed_traffic_uses_moves_with_the_other_one(edits):
    """10.30.128.0/17 sent into the new tunnel by day would drop whatever nobody listed there."""
    m = model(edits)
    best = solve(m)
    assert best.ids[best.ids.index(ROUTE + "_low") + 1] == HIGH
    names, _ = phases(m, best)
    assert names[best.ids.index(HIGH)] == "window"
    assert "no listed traffic" in why_here(m, best.ids)[HIGH]["why"].lower()


def test_the_recut_plan_keeps_both_halves_together_too():
    plans, site = load()
    m = build({"aws": load("aws-split")[0]["aws-split"], "azure": plans["azure"]}, site, [BYPASS])
    ids = solve(m).ids
    assert ids.index(HIGH) == ids.index(ROUTE + "_low") + 1


def test_going_back_takes_the_unlisted_half_back_too():
    m = model([SPLIT, BYPASS])
    ids = solve(m).ids
    now = live(m, ids[: ids.index(HIGH) + 1], failed=BYPASS + ":off")
    assert HIGH in now.back.ids and all(r.up for r in now.back.final)


def test_access_is_taken_away_after_the_window_not_before():
    m = model()
    best = solve(m)
    names, _ = phases(m, best)
    assert names[best.ids.index(SG_OLD)] == "after"


def test_the_time_a_failed_step_took_counts():
    """Booking API is down after conn. The failed trim took 2 + 2 minutes, and undoing conn takes 2 + 3."""
    m = model()
    ids = solve(m).ids
    now = live(m, ids[: ids.index(TRIM)], failed=TRIM)
    assert now.spent["Reports to booking API"] == 4
    assert now.back.ids == [CONN] and now.back.down["Reports to booking API"] == 5


def test_a_search_that_takes_too_long_ends_with_an_explanation():
    m = model()
    m.deadline = 0
    with pytest.raises(InputError, match="too long"):
        solve(m)


def test_going_back_ends_with_the_bypass_off():
    m = model([SPLIT, BYPASS])
    ids = solve(m).ids
    for failed in (HIGH, FIREWALL):
        now = live(m, ids[: ids.index(failed)], failed=failed)
        assert set(ids[: ids.index(failed)]) & {CONN, TRIM, BYPASS + ":on"} <= set(now.back.ids)
        assert now.back.ids[-1] == BYPASS + ":on" and not sum(now.back.down.values())
