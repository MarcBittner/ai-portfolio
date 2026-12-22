"""First-match evaluation, shadow analysis, packet-capture reading and the support note."""

import re
from ipaddress import IPv4Address

from .model import Flow, Policy, Rule


def could_match(rule: Rule, flow: Flow) -> bool:
    return (
        rule.enabled
        and any(flow.src in n for n in rule.src)
        and any(flow.dst in n for n in rule.dst)
        and any(p in ("ip", flow.proto) and low <= flow.port <= high for p, low, high in rule.services)
    )


def decide(policy: Policy, flow: Flow) -> dict:
    """Walk the rules in order. A rule with an unreadable condition cannot decide, only cast doubt."""
    doubts = []
    for rule in policy.rules:
        if not could_match(rule, flow):
            continue
        if rule.unknown:
            doubts.append({"rule": rule.name, "line": rule.line, "action": rule.action, "why": rule.unknown})
            continue
        return {"action": rule.action, "rule": rule.name, "line": rule.line, "notes": rule.notes, "doubts": doubts}
    return {"action": "deny", "rule": "implicit deny", "line": None, "notes": [], "doubts": doubts}


def status(decision: dict, expected: str) -> str:
    if any(d["action"] != decision["action"] for d in decision["doubts"]):
        return "check"
    return "pass" if decision["action"] == expected else "fail"


def covers(first: Rule, later: Rule) -> bool:
    def nets(a: list, b: list) -> bool:
        return all(any(y.subnet_of(x) for x in a) for y in b)

    services = all(
        any(p in ("ip", q) and low <= qlow and qhigh <= high for p, low, high in first.services)
        for q, qlow, qhigh in later.services
    )
    return nets(first.src, later.src) and nets(first.dst, later.dst) and services


def overlaps(first: Rule, later: Rule) -> bool:
    def nets(a: list, b: list) -> bool:
        return any(x.overlaps(y) for x in a for y in b)

    services = any(
        (p == q or "ip" in (p, q)) and low <= qhigh and qlow <= high
        for p, low, high in first.services
        for q, qlow, qhigh in later.services
    )
    return nets(first.src, later.src) and nets(first.dst, later.dst) and services


def finding(kind: str, first: Rule, later: Rule, text: str) -> dict:
    return {"kind": kind, "rule": later.name, "line": later.line, "by": first.name, "by_line": first.line, "text": text}


def rule_order(policy: Policy) -> list[dict]:
    """A later rule that never matches, or a specific deny that an earlier permit partly undoes."""
    found = []
    live = [r for r in policy.rules if r.enabled and not r.unknown]
    for index, later in enumerate(live):
        label = f"'{later.name}' (line {later.line})"
        covering = next((r for r in live[:index] if covers(r, later)), None)
        if covering:
            kind = "shadowed" if covering.action != later.action else "redundant"
            text = f"{label} never takes effect: '{covering.name}' (line {covering.line}) matches all of its traffic first."
            found.append(finding(kind, covering, later, text))
            continue
        catch_all = all(n.prefixlen == 0 for n in later.src)
        if later.action != "deny" or catch_all:
            continue
        for first in live[:index]:
            if first.action == "permit" and overlaps(first, later):
                text = (
                    f"Deny {label} is partly undone: permit '{first.name}' (line {first.line}) is read first "
                    "and lets some of the traffic it should block through."
                )
                found.append(finding("overlap", first, later, text))
                break
    return found


IP = r"(\d{1,3}(?:\.\d{1,3}){3})"
CAPTURE = re.compile(rf"\bIP {IP}(?:\.(\d{{1,5}}))? > {IP}(?:\.(\d{{1,5}}))?: (Flags|UDP|ICMP)")


def read_capture(line: str) -> Flow:
    """Read one line of `tcpdump -nn` output."""
    m = CAPTURE.search(line)
    if not m:
        raise ValueError("not a tcpdump -nn line with an IPv4 TCP, UDP or ICMP packet")
    proto = {"Flags": "tcp", "UDP": "udp", "ICMP": "icmp"}[m[5]]
    if proto != "icmp" and m[4] is None:
        raise ValueError("the destination port is missing")
    number = 0 if proto == "icmp" else int(m[4])
    if number > 65535:
        raise ValueError("port is out of range")
    return Flow(IPv4Address(m[1]), IPv4Address(m[3]), proto, number)


def support_note(device: str, policy: Policy, results: list[dict], findings: list[dict]) -> str:
    bad = [r for r in results if r["status"] != "pass"]
    out = [
        f"# {device}: policy integration note",
        "",
        f"Test packets: {len(results) - len(bad)} of {len(results)} behaved as the policy intends.",
    ]
    if bad:
        out += ["", "## Packets to look at"]
        for r in bad:
            d = r["decision"]
            where = f"line {d['line']} ({d['rule']})" if d["line"] else d["rule"]
            out.append(f"- **{r['name']}** ({r['packet']}): expected {r['expect']}, device rules say {d['action']} at {where}.")
            out += [f"  - In doubt: line {x['line']} would {x['action']}; {'; '.join(x['why'])}." for x in d["doubts"]]
    if findings:
        out += ["", "## Rule order", *[f"- {f['text']}" for f in findings]]
    if policy.unread:
        out += [
            "",
            "## Lines the reader did not use",
            *[f"- line {u['line']}: `{u['text']}` ({u['why']})" for u in policy.unread],
        ]
    return "\n".join(out) + "\n"
