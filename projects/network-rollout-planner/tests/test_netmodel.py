import pytest

from rollout import netmodel as nm


def env():
    return {
        "nodes": [{"name": "l1", "user": "a@x", "tags": [], "ip": "100.64.0.1", "kind": "laptop"},
                  {"name": "sr", "user": None, "tags": ["tag:router"], "ip": "100.64.2.1", "kind": "router"},
                  {"name": "sr2", "user": None, "tags": ["tag:router"], "ip": "100.64.2.2", "kind": "router"}],
        "routers": {"sr": {"network": "n1", "advertise": ["10.0.0.0/16"], "approved": []},
                    "sr2": {"network": "n2", "advertise": ["10.0.1.0/24"], "approved": ["10.0.1.0/24"]}},
    }


def policy(**kw):
    p = {"groups": {"group:g": ["a@x"]}, "tagOwners": {"tag:router": ["autogroup:admin"]}, "hosts": {"db": "10.0.1.5/32"},
         "acls": [{"action": "accept", "src": ["group:g"], "dst": ["db:5432"]}], "autoApprovers": {"routes": {}}}
    p.update(kw)
    return p


def probe(**kw):
    return {"src": "l1", "dst_label": "db", "dst_ip": "10.0.1.5", "dst_node": None, "network": "n2", "port": 5432, **kw}


def test_default_deny_and_port_near_miss():
    r = nm.evaluate(policy(), env(), probe(port=5433))
    assert r.verdict == "deny" and not r.acl_ok and r.near_port == (0, 0)


def test_ports_ranges_and_lists():
    assert nm.ports_match("22,8000-8100", 8050) and not nm.ports_match("22,8000-8100", 23) and nm.ports_match("*", 1)


def test_allow_when_route_effective():
    r = nm.evaluate(policy(), env(), probe())
    assert r.verdict == "allow" and r.route_state == "ok" and r.routers == ["sr2"]


def test_unapproved_route_is_reported_not_silently_used():
    e = env()
    e["routers"]["sr2"]["approved"] = []
    r = nm.evaluate(policy(), e, probe())
    assert r.verdict == "deny" and r.route_state == "unapproved" and r.unapproved == [("sr2", "10.0.1.0/24")]


def test_autoapprover_needs_matching_tag_and_covering_prefix():
    e = env()
    e["routers"]["sr2"]["approved"] = []
    ok = policy(autoApprovers={"routes": {"10.0.0.0/16": ["tag:router"]}})
    assert nm.evaluate(ok, e, probe()).verdict == "allow"
    wrong = policy(autoApprovers={"routes": {"10.9.0.0/16": ["tag:router"]}})
    assert nm.evaluate(wrong, e, probe()).route_state == "unapproved"


def test_longest_prefix_wins_and_wrong_network_is_misrouted():
    p = policy(autoApprovers={"routes": {"10.0.0.0/16": ["tag:router"]}})
    e = env()
    e["routers"]["sr2"]["advertise"] = []
    e["routers"]["sr"]["advertise"] = ["10.0.0.0/16"]
    r = nm.evaluate(p, e, probe(network="n2"))
    assert r.route_state == "misrouted" and r.routers == ["sr"]


def test_equal_prefix_in_two_networks_is_ambiguous():
    e = env()
    e["routers"]["sr"]["advertise"] = ["10.0.1.0/24"]
    p = policy(autoApprovers={"routes": {"10.0.1.0/24": ["tag:router"]}})
    assert nm.evaluate(p, e, probe()).route_state == "ambiguous"


def test_unadvertised_when_no_router_covers():
    e = env()
    e["routers"]["sr2"]["advertise"] = []
    assert nm.evaluate(policy(), e, probe()).route_state == "unadvertised"


def test_mesh_node_destination_needs_no_route():
    p = policy(acls=[{"action": "accept", "src": ["group:g"], "dst": ["tag:router:22"]}])
    r = nm.evaluate(p, env(), probe(dst_node="sr", dst_ip="100.64.2.1", dst_label="sr", port=22, network=None))
    assert r.verdict == "allow" and r.route_state == "n/a"


@pytest.mark.parametrize("src,expect", [("*", True), ("group:g", True), ("a@x", True), ("tag:router", False), ("autogroup:member", True)])
def test_source_selectors(src, expect):
    assert nm.src_matches(policy(), src, env()["nodes"][0]) is expect


def test_wildcard_destination_matches_everything():
    p = policy(acls=[{"action": "accept", "src": ["*"], "dst": ["*:*"]}])
    assert nm.evaluate(p, env(), probe(port=1)).acl_ok


def test_check_refs_finds_undefined_names_and_bad_ports():
    p = policy(acls=[{"action": "accept", "src": ["group:nope"], "dst": ["tag:ghost:22", "nohost:80", "db:x"]}])
    kinds = sorted((e["kind"], e["ref"]) for e in nm.check_refs(p))
    assert kinds == [("group", "group:nope"), ("host", "nohost"), ("ports", "db:x"), ("tag", "tag:ghost")]
