from carryover import net
from carryover.parse import load_yaml


def test_cover_needs_every_address():
    assert net.covers(["10.0.0.0/25", "10.0.0.128/25"], "10.0.0.0/24")
    assert not net.covers(["10.0.0.0/25"], "10.0.0.0/24")
    assert not net.covers(["10.0.0.0/16"], "10.0.1.0/24", ["10.0.1.8/32"])
    assert not net.covers(["not a range"], "10.0.0.0/24")


def policies(spec, ns="a"):
    docs = load_yaml(f"kind: NetworkPolicy\nmetadata: {{name: p, namespace: {ns}}}\nspec:\n{spec}")
    return net.Policies(docs, "a", {"app": "x", "tier": "web"})


def test_policy_in_another_namespace_selects_nothing():
    assert policies("  podSelector: {}\n  policyTypes: [Egress]", "b").allows_cidrs("Egress", ["1.1.1.1/32"], 443) == (True, None)


def test_empty_selector_with_no_rules_denies_everything():
    p = policies("  podSelector: {}\n  policyTypes: [Ingress, Egress]")
    assert not p.allows_cidrs("Egress", ["1.1.1.1/32"], 443)[0]
    assert not p.allows_dns(["10.0.0.0/24"])[0]


def test_policy_without_types_only_limits_inbound():
    p = policies("  podSelector: {}\n  ingress: []")
    assert p.allows_cidrs("Egress", ["1.1.1.1/32"], 443)[0]
    assert not p.allows_cidrs("Ingress", ["1.1.1.1/32"], 443)[0]


def test_match_expressions():
    spec = """  podSelector:
    matchExpressions:
      - {key: tier, operator: NotIn, values: [web]}
  policyTypes: [Egress]"""
    assert policies(spec).allows_cidrs("Egress", ["1.1.1.1/32"], 443)[0]


def test_port_range_and_protocol():
    spec = """  podSelector: {}
  policyTypes: [Egress]
  egress:
    - to: [{ipBlock: {cidr: 10.0.0.0/8}}]
      ports: [{protocol: TCP, port: 5000, endPort: 6000}]"""
    p = policies(spec)
    assert p.allows_cidrs("Egress", ["10.1.0.0/16"], 5432)[0]
    assert not p.allows_cidrs("Egress", ["10.1.0.0/16"], 6001)[0]
    assert not p.allows_cidrs("Egress", ["10.1.0.0/16"], 5432, "udp")[0]


def test_dns_needs_the_right_namespace():
    spec = """  podSelector: {}
  policyTypes: [Egress]
  egress:
    - to: [{namespaceSelector: {matchLabels: {kubernetes.io/metadata.name: %s}}}]
      ports: [{protocol: UDP, port: 53}]"""
    assert policies(spec % "kube-system").allows_dns([])[0]
    assert not policies(spec % "monitoring").allows_dns([])[0]
