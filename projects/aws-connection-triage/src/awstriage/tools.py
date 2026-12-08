"""Read-only investigation tools. Each tests one hypothesis against the raw evidence and returns the lines it relied on.

The same functions are served over MCP (``mcp.py``), so an external client can run the checks one by one.
"""

from __future__ import annotations

import ipaddress
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from .fixtures import LEDGER_NAME, NOW, Incident

VPC = ipaddress.ip_network("10.20.0.0/16")
DB_SUBNET = ipaddress.ip_network("10.20.2.0/24")
DB_PORTS = {5432, 3306, 1433}
MIN_SIGNAL = 3


@dataclass
class Result:
    hypothesis: str
    supported: bool
    summary: str
    refs: list[dict] = field(default_factory=list)
    facts: dict = field(default_factory=dict)


def ref(inc: Incident, source: str, idx: int) -> dict:
    return {"source": source, "line": idx + 1, "text": inc.lines(source)[idx]}


def _grep(inc: Incident, source: str, pattern: str) -> list[int]:
    rx = re.compile(pattern)
    return [i for i, ln in enumerate(inc.lines(source)) if rx.search(ln)]


def _flows(inc: Incident) -> list[tuple[int, dict]]:
    out = []
    for i, ln in enumerate(inc.lines("flow_logs")):
        p = ln.split()
        if len(p) >= 14:
            out.append((i, {"eni": p[2], "src": p[3], "dst": p[4], "sport": int(p[5]), "dport": int(p[6]), "action": p[12]}))
    return out


def _internal(ip: str) -> bool:
    return ipaddress.ip_address(ip) in VPC


def _template_value(inc: Incident, pattern: str) -> tuple[int, re.Match] | None:
    for i, ln in enumerate(inc.lines("template")):
        m = re.search(pattern, ln)
        if m:
            return i, m
    return None


def _pcap(inc: Incident) -> list[tuple[int, dict]]:
    rx = re.compile(r"^\s*(\d+)\s+([\d.]+)\s+(\S+) -> (\S+)\s+(\S+)\s+(\d+)\s+(.*)$")
    out = []
    for i, ln in enumerate(inc.lines("pcap")):
        m = rx.match(ln)
        if m:
            out.append((i, {"t": float(m[2]), "src": m[3], "dst": m[4], "proto": m[5], "info": m[7]}))
    return out


def check_dns(inc: Incident) -> Result:
    h = "DNS answers point at a different address than the stack's current endpoint"
    answers = [(i, m[1]) for i in _grep(inc, "dns_log", re.escape(LEDGER_NAME) + r"\. A NOERROR") if (m := re.search(r"NOERROR (\S+)", inc.lines("dns_log")[i]))]
    out = _template_value(inc, r"LedgerNlbPrivateIp: \{Value: (\S+)\}")
    if not answers or not out:
        return Result(h, False, "no ledger lookups or no stack output to compare")
    expected = out[1][1].rstrip("}")
    stale = [(i, a) for i, a in answers if a != expected]
    if not stale:
        return Result(h, False, f"{LEDGER_NAME} resolves to {expected}, which is the stack's current endpoint")
    refs = [ref(inc, "dns_log", i) for i, _ in stale[:2]] + [ref(inc, "template", out[0])]
    rec_line = _grep(inc, "template", r"Name: " + re.escape(LEDGER_NAME))
    if rec_line:
        refs.append(ref(inc, "template", rec_line[0]))
    syn = [i for i, p in _pcap(inc) if p["dst"] == stale[0][1] and "[SYN]" in p["info"]]
    refs += [ref(inc, "pcap", i) for i in syn[:2]]
    return Result(h, True, f"{LEDGER_NAME} still resolves to {stale[0][1]} but the stack now exports {expected}; SYNs to the old address get no reply",
                  refs, {"answer": stale[0][1], "expected": expected, "lookups": len(stale), "syn_unanswered": len(syn)})


def check_security_group(inc: Incident) -> Result:
    h = "A security group does not allow the app tier to reach the database port"
    rej = [(i, f) for i, f in _flows(inc) if f["action"] == "REJECT" and _internal(f["src"]) and ipaddress.ip_address(f["dst"]) in DB_SUBNET
           and f["dport"] in DB_PORTS]
    if len(rej) < MIN_SIGNAL:
        return Result(h, False, f"{len(rej)} internal rejects towards the database subnet; below the threshold of {MIN_SIGNAL}")
    port = Counter(f["dport"] for _, f in rej).most_common(1)[0][0]
    allowed = [int(m[1]) for ln in inc.lines("template") if "SourceSecurityGroupId: !Ref AppSecurityGroup" in ln and (m := re.search(r"FromPort: (\d+)", ln))]
    if port in allowed:
        return Result(h, False, f"rejects on {port} exist but DbSecurityGroup already allows AppSecurityGroup on it")
    ing = [i for i, ln in enumerate(inc.lines("template")) if "SourceSecurityGroupId" in ln]
    refs = [ref(inc, "flow_logs", i) for i, _ in rej[:3]] + [ref(inc, "template", i) for i in ing]
    return Result(h, True, f"{len(rej)} REJECTs from the app subnet to the database on tcp/{port}; DbSecurityGroup has no ingress from AppSecurityGroup on that port",
                  refs, {"port": port, "rejects": len(rej), "dst": rej[0][1]["dst"], "eni": rej[0][1]["eni"]})


def check_nacl(inc: Incident) -> Result:
    h = "A network ACL drops the return traffic on ephemeral ports"
    rej = [(i, f) for i, f in _flows(inc) if f["action"] == "REJECT" and _internal(f["src"]) and f["sport"] in (80, 443) and f["dport"] >= 1024]
    if len(rej) < MIN_SIGNAL:
        return Result(h, False, f"{len(rej)} rejected replies from a listener port to an ephemeral port; below the threshold of {MIN_SIGNAL}")
    rule = [(i, m) for i, ln in enumerate(inc.lines("template")) if (m := re.search(r"Egress: true.*PortRange: \{From: (\d+), To: (\d+)\}", ln))]
    if not rule:
        return Result(h, False, "no egress rule found in the template to compare against")
    lo, hi = int(rule[0][1][1]), int(rule[0][1][2])
    if lo <= rej[0][1]["dport"] <= hi:
        return Result(h, False, f"egress rule covers {lo}-{hi}; the rejects are not explained by it")
    acc = [i for i, f in _flows(inc) if f["action"] == "ACCEPT" and f["dport"] == 443 and f["eni"] == rej[0][1]["eni"]]
    refs = [ref(inc, "flow_logs", acc[0])] if acc else []
    refs += [ref(inc, "flow_logs", i) for i, _ in rej[:2]] + [ref(inc, "template", rule[0][0])]
    syn = [i for i, p in _pcap(inc) if "no ACK from client" in p["info"]]
    refs += [ref(inc, "pcap", i) for i in syn[:1]]
    return Result(h, True, f"inbound tcp/443 is ACCEPTed but {len(rej)} replies to ephemeral ports are REJECTed; the stateless NACL egress rule allows only {lo}-{hi}",
                  refs, {"rejects": len(rej), "eni": rej[0][1]["eni"], "rule_from": lo, "rule_to": hi, "needed": "1024-65535"})


def check_tls(inc: Incident) -> Result:
    h = "The served certificate is expired or the handshake fails on the certificate"
    cert = {m[1]: m[2] for ln in inc.lines("certs") if (m := re.match(r"(\w+): (.*)", ln))}
    na = cert.get("NotAfter", "")
    if not na:
        return Result(h, False, "no certificate record")
    days = (date.fromisoformat(NOW[:10]) - date.fromisoformat(na)).days
    if days <= 0:
        return Result(h, False, f"certificate for {cert.get('DomainName')} is valid until {na}; {-days} days left")
    fail = _grep(inc, "alb_log", r"certificate_expired")
    alert = _grep(inc, "pcap", r"Certificate Expired")
    refs = [ref(inc, "certs", i) for i in _grep(inc, "certs", r"NotAfter|RenewalEligibility")]
    refs += [ref(inc, "alb_log", i) for i in fail[:2]] + [ref(inc, "pcap", i) for i in alert[:1]]
    return Result(h, True, f"certificate for {cert.get('DomainName')} expired {days} days ago ({na}); {len(fail)} handshakes failed with certificate_expired; auto-renewal: {cert.get('RenewalEligibility')}",
                  refs, {"domain": cert.get("DomainName"), "not_after": na, "days_expired": days, "failed_handshakes": len(fail),
                         "renewal": cert.get("RenewalEligibility", "")})


def check_mtu(inc: Incident) -> Result:
    h = "Path MTU discovery is blackholed: large DF segments are retransmitted and the ICMP reply never reaches the sender"
    pk = _pcap(inc)
    icmp = [(i, int(m[1])) for i, p in pk if p["proto"] == "ICMP" and (m := re.search(r"Fragmentation needed.*MTU=(\d+)", p["info"]))]
    big = [(i, int(m[1])) for i, p in pk if "Retransmission" in p["info"] and "DF" in p["info"] and (m := re.search(r"Len=(\d+)", p["info"]))]
    if not icmp:
        return Result(h, False, "no 'fragmentation needed' ICMP in the capture")
    mtu = icmp[0][1]
    over = [(i, ln) for i, ln in big if ln + 40 > mtu]
    if len(over) < MIN_SIGNAL:
        return Result(h, False, f"{len(over)} retransmitted segments larger than the path MTU {mtu}; below the threshold of {MIN_SIGNAL}")
    mss = next((int(m[1]) for ln in inc.lines("edge_config") if (m := re.search(r"set tcp-mss (\d+)", ln))), None)
    cfg = _grep(inc, "edge_config", r"set mtu |set tcp-mss")
    refs = [ref(inc, "pcap", i) for i, _ in icmp[:2]] + [ref(inc, "pcap", i) for i, _ in over[:2]] + [ref(inc, "edge_config", i) for i in cfg]
    return Result(h, True, f"{len(over)} retransmissions of {over[0][1]}-byte DF segments against a tunnel MTU of {mtu}; the sender never shrinks them",
                  refs, {"mtu": mtu, "segment": over[0][1], "retransmits": len(over), "icmp_sent": len(icmp), "mss_clamp": mtu - 40,
                         "tcp_mss_configured": mss or 0})


def check_waf(inc: Incident) -> Result:
    h = "The WAF blocks a partner's legitimate requests"
    cidr = _template_value(inc, r'PartnerCidrs: .*Default: "([\d./]+)"')
    if not cidr:
        return Result(h, False, "no partner CIDR parameter in the template")
    net = ipaddress.ip_network(cidr[1][1])
    blocks = []
    for i, ln in enumerate(inc.lines("waf_log")):
        m = re.match(r"\S+ BLOCK (\S+) (\S+) (\S+) rule=(\S+) len=(\d+)", ln)
        if m and ipaddress.ip_address(m[1]) in net:
            blocks.append((i, m[1], m[3], m[4], int(m[5])))
    if len(blocks) < MIN_SIGNAL:
        return Result(h, False, f"{len(blocks)} blocks from partner address space; scanner blocks elsewhere are the WAF doing its job")
    rule = Counter(b[3] for b in blocks).most_common(1)[0][0]
    top = Counter(b[1] for b in blocks).most_common(1)[0][0]
    refs = [ref(inc, "waf_log", b[0]) for b in blocks[:3]] + [ref(inc, "template", cidr[0])]
    return Result(h, True, f"{len(blocks)} partner requests blocked by {rule} on {blocks[0][2]}; the partner range is known and the bodies are large legitimate callbacks",
                  refs, {"blocks": len(blocks), "rule": rule, "ip": top, "path": blocks[0][2], "max_len": max(b[4] for b in blocks)})


CHECKS: dict[str, Callable[[Incident], Result]] = {
    "check_dns": check_dns, "check_security_group": check_security_group, "check_nacl": check_nacl,
    "check_tls": check_tls, "check_mtu": check_mtu, "check_waf": check_waf,
}

ORDER = {
    "timeout": ["check_dns", "check_security_group", "check_nacl", "check_mtu", "check_tls", "check_waf"],
    "tls": ["check_tls", "check_dns", "check_security_group", "check_nacl", "check_mtu", "check_waf"],
    "stall": ["check_mtu", "check_dns", "check_security_group", "check_nacl", "check_tls", "check_waf"],
    "http403": ["check_waf", "check_tls", "check_dns", "check_security_group", "check_nacl", "check_mtu"],
    "slow": ["check_dns", "check_security_group", "check_nacl", "check_tls", "check_mtu", "check_waf"],
}
