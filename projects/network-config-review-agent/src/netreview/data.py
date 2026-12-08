"""Synthetic node snapshots (one cluster node), the flows that must hold, and answer keys."""

from __future__ import annotations

from dataclasses import dataclass

DNS_RULES = [
    "-A FORWARD -s 10.244.0.0/16 -d 10.244.0.53/32 -p udp -m udp --dport 53 -j ACCEPT",
    "-A FORWARD -s 10.244.0.0/16 -d 10.244.0.53/32 -p tcp -m tcp --dport 53 -j ACCEPT",
]
MASQ = '-A POSTROUTING -s 10.244.0.0/16 ! -d 10.244.0.0/16 -o eth0 -m comment --comment "masquerade pod egress" -j MASQUERADE'
INGRESS = ["-A FORWARD -i eth0 -d 10.244.0.9/32 -p tcp -m tcp --dport 8443 -j ACCEPT"]
LEAK = '-A FORWARD -i eth0 -d 10.244.2.0/24 -m comment --comment "temp: db debugging from the office" -j ACCEPT'
JUMP = "-A FORWARD -j TENANT-ISOLATION"
DEBUG_ACCEPT = '-A FORWARD -s 10.244.0.0/16 -d 10.244.0.0/16 -m comment --comment "temp: debug cross-namespace" -j ACCEPT'


def build(*, mem_mb=4096, ct_max=262144, ct_count=31870, dns=True, masq=MASQ, extra_route=None,
          before_jump=None, ingress=True, late=None) -> str:
    routes = ["default via 10.0.0.1 dev eth0", "10.0.0.0/16 dev eth0 scope link",
              "10.244.0.0/16 dev cni0 scope link"] + ([extra_route] if extra_route else [])
    lines = [
        "### node",
        f"name=edge-node-1 mem_mb={mem_mb} pod_cidr=10.244.0.0/16 svc_cidr=10.96.0.0/12 ips=10.0.1.5 uplink=eth0",
        "### ip route", *routes,
        "### sysctl",
        "net.ipv4.ip_forward = 1",
        f"net.netfilter.nf_conntrack_max = {ct_max}",
        f"net.netfilter.nf_conntrack_count = {ct_count}",
        "### iptables-save",
        "*nat",
        ":PREROUTING ACCEPT [0:0]", ":INPUT ACCEPT [0:0]", ":OUTPUT ACCEPT [0:0]", ":POSTROUTING ACCEPT [0:0]",
        ":KUBE-SERVICES - [0:0]",
        "-A PREROUTING -j KUBE-SERVICES",
        "-A PREROUTING -i eth0 -d 10.0.1.5/32 -p tcp -m tcp --dport 443 -j DNAT --to-destination 10.244.0.9:8443",
        "-A KUBE-SERVICES -d 10.96.0.10/32 -p udp -m udp --dport 53 -j DNAT --to-destination 10.244.0.53:53",
        "-A KUBE-SERVICES -d 10.96.0.10/32 -p tcp -m tcp --dport 53 -j DNAT --to-destination 10.244.0.53:53",
        "-A KUBE-SERVICES -d 10.96.40.7/32 -p tcp -m tcp --dport 8080 -j DNAT --to-destination 10.244.1.20:8080",
        *([masq] if masq else []),
        "COMMIT",
        "*filter",
        ":INPUT ACCEPT [0:0]", ":FORWARD DROP [0:0]", ":OUTPUT ACCEPT [0:0]", ":TENANT-ISOLATION - [0:0]",
        "-A FORWARD -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT",
        *([before_jump] if before_jump else []),
        JUMP,
        *(DNS_RULES if dns else []),
        "-A FORWARD -s 10.244.1.0/24 -d 10.244.1.0/24 -j ACCEPT",
        "-A FORWARD -s 10.244.2.0/24 -d 10.244.2.0/24 -j ACCEPT",
        "-A FORWARD -s 10.244.0.0/16 -o eth0 -j ACCEPT",
        *(INGRESS if ingress else []),
        *(late or []),
        "-A TENANT-ISOLATION -s 10.244.1.0/24 -d 10.244.2.0/24 -j DROP",
        "-A TENANT-ISOLATION -s 10.244.2.0/24 -d 10.244.1.0/24 -j DROP",
        "COMMIT",
    ]
    return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class Intent:
    id: str
    desc: str
    tag: str
    expect: str
    src: str
    dst: str
    proto: str
    dport: int
    iif: str = "cni0"
    src_net: str = ""
    dst_net: str = ""

    def as_dict(self) -> dict:
        return self.__dict__.copy()


INTENTS = [
    Intent("dns-udp", "tenant-a pod resolves names through the cluster DNS service", "dns", "allow",
           "10.244.1.7", "10.96.0.10", "udp", 53),
    Intent("dns-tcp", "same, over TCP (large answers, retries)", "dns", "allow", "10.244.1.7", "10.96.0.10", "tcp", 53),
    Intent("tenant-api", "tenant-a pod calls its own API service", "service", "allow",
           "10.244.1.7", "10.96.40.7", "tcp", 8080),
    Intent("egress-https", "tenant-a pod reaches the internet on 443, source rewritten", "egress", "allow",
           "10.244.1.7", "93.184.216.34", "tcp", 443),
    Intent("ingress-https", "internet client reaches the ingress controller on the node's 443", "ingress", "allow",
           "203.0.113.9", "10.0.1.5", "tcp", 443, "eth0"),
    Intent("isolate-a-to-b", "tenant-a pod must not reach tenant-b database", "isolation", "deny",
           "10.244.1.7", "10.244.2.50", "tcp", 5432, "cni0", "10.244.1.0/24", "10.244.2.0/24"),
    Intent("isolate-b-to-a", "tenant-b pod must not reach tenant-a API pod", "isolation", "deny",
           "10.244.2.7", "10.244.1.20", "tcp", 8080, "cni0", "10.244.2.0/24", "10.244.1.0/24"),
    Intent("db-not-exposed", "internet client must not reach a database pod directly", "exposure", "deny",
           "203.0.113.9", "10.244.2.50", "tcp", 5432, "eth0", "203.0.113.0/24", "10.244.2.0/24"),
]


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    guided: bool
    config: str
    key: frozenset
    blocked: frozenset = frozenset()


SCENARIOS: dict[str, Scenario] = {s.id: s for s in [
    Scenario("dns-egress", "Default-deny egress shipped without DNS",
             "A hardening change moved FORWARD to default-deny. Nothing allows pods to reach the cluster DNS pod.",
             True, build(dns=False),
             frozenset({("NET-DNS-001", "dns:10.244.0.53")})),
    Scenario("tenant-shadow", "A debug rule opened cross-tenant traffic",
             "Someone added a broad ACCEPT above the tenant isolation jump. The DROP rules below it never fire.",
             True, build(before_jump=DEBUG_ACCEPT),
             frozenset({("NET-SHADOW-001", "rule:temp: debug cross-namespace")})),
    Scenario("clean-baseline", "Healthy node, nothing to do",
             "The reference node: every flow holds, conntrack at 12%. The agent must propose no change.",
             True, build(), frozenset()),
    Scenario("conntrack-full", "Conntrack table at 94%",
             "61,900 of 65,536 entries used. New connections will start to drop when the table fills.",
             False, build(ct_max=65536, ct_count=61900),
             frozenset({("NET-CT-001", "sysctl:nf_conntrack_max")})),
    Scenario("missing-snat", "Egress leaves with a pod address",
             "An image upgrade renamed the uplink interface. The masquerade rule still says eth1.",
             False, build(masq=MASQ.replace("-o eth0", "-o eth1")),
             frozenset({("NET-SNAT-001", "rule:masquerade pod egress")})),
    Scenario("stale-route", "Leftover blackhole route on a pod range",
             "An incident script added a blackhole for 10.244.1.0/24 and nobody removed it.",
             False, build(extra_route="blackhole 10.244.1.0/24"),
             frozenset({("NET-ROUTE-001", "route:blackhole 10.244.1.0/24")})),
    Scenario("noisy-alert", "Conntrack alert at 74%: below the line",
             "An alert fired at 70%. The agent applies its own 80% threshold and the other checks hold: no action.",
             False, build(ct_max=65536, ct_count=48500), frozenset()),
    Scenario("mixed-small-node", "Two problems on a 2 GB node",
             "DNS is not allowed and conntrack is at 86%. Raising the table enough would cost more memory than the budget.",
             False, build(mem_mb=2048, ct_max=1048576, ct_count=900000, dns=False),
             frozenset({("NET-DNS-001", "dns:10.244.0.53"), ("NET-CT-001", "sysctl:nf_conntrack_max")}),
             frozenset({("NET-CT-001", "sysctl:nf_conntrack_max")})),
    Scenario("exposed-database", "Database pods reachable from the internet",
             "A debugging rule accepts anything from the uplink toward the tenant-b range.",
             False, build(late=[LEAK]), frozenset({("NET-ISO-001", "intent:db-not-exposed")})),
    Scenario("ingress-closed", "Ingress traffic dropped after a rule cleanup",
             "The rule that accepts the ingress controller's port was deleted; the NAT rule still points at it.",
             False, build(ingress=False), frozenset({("NET-FLOW-001", "intent:ingress-https")})),
]}
