"""Deterministic review: intents, lints, fixes, post-change re-simulation, rollback plans."""

from __future__ import annotations

import hashlib
import ipaddress
import math
import re
from dataclasses import dataclass, field

from . import netfilter as nf
from .data import INTENTS, Intent

CT_ALERT = 0.80
CT_TARGET = 0.40
CT_ENTRY_BYTES = 320
MEM_BUDGET = 0.05
WATCHDOG_SECONDS = 300
CT_MAX_KEY = "net.netfilter.nf_conntrack_max"
CT_COUNT_KEY = "net.netfilter.nf_conntrack_count"

RULES = {
    "NET-SHADOW-001": ("Isolation rule never fires",
                       "an earlier ACCEPT decides the traffic a DROP rule exists to stop", 100),
    "NET-ISO-001": ("Traffic that must be denied is delivered", "a flow marked must-deny reaches its destination", 100),
    "NET-DNS-001": ("Pods cannot reach cluster DNS",
                    "default-deny forwarding has no rule for the DNS pod, so every lookup times out", 80),
    "NET-FLOW-001": ("Required flow is dropped", "a flow marked must-allow is dropped by the filter table", 70),
    "NET-ROUTE-001": ("Route discards or misdirects traffic",
                      "a more specific route overrides the connected route for a pod or service range", 80),
    "NET-SNAT-001": ("Egress leaves without source NAT",
                     "private pod addresses would reach the internet, replies cannot return", 70),
    "NET-CT-001": ("Conntrack table close to full", "once the table fills the kernel drops new connections", 60),
}


@dataclass
class Finding:
    rule_id: str
    subject: str
    facts: dict
    evidence: list[dict] = field(default_factory=list)
    intents: list[str] = field(default_factory=list)

    @property
    def key(self) -> tuple[str, str]:
        return self.rule_id, self.subject

    @property
    def id(self) -> str:
        return f"{self.rule_id}-{hashlib.sha1(self.subject.encode()).hexdigest()[:8]}"

    @property
    def title(self) -> str:
        return RULES[self.rule_id][0]

    @property
    def priority(self) -> int:
        return RULES[self.rule_id][2] + 5 * len(self.intents)

    @property
    def severity(self) -> str:
        return "critical" if RULES[self.rule_id][2] >= 100 else "high" if RULES[self.rule_id][2] >= 70 else "medium"

    def as_dict(self) -> dict:
        return {"id": self.id, "rule_id": self.rule_id, "subject": self.subject, "title": self.title,
                "meaning": RULES[self.rule_id][1], "severity": self.severity, "priority": self.priority,
                "facts": self.facts, "evidence": self.evidence, "intents": self.intents}


def _ev(cfg: nf.Config, line: int | None, role: str) -> dict | None:
    if not line:
        return None
    return {"line": line, "text": cfg.text_at(line).strip(), "role": role}


def run_intent(cfg: nf.Config, it: Intent) -> dict:
    tr = nf.simulate(cfg, it.src, it.dst, it.proto, it.dport, it.iif)
    code = ""
    if it.expect == "allow":
        if not tr.delivered:
            code = "route" if tr.verdict in ("NO_ROUTE", "BLACKHOLE") else "drop"
        elif tr.need_snat and not tr.snat:
            code = "snat"
    elif tr.delivered:
        code = "leak"
    return {**it.as_dict(), "ok": not code, "code": code, "trace": tr.as_dict(), "_tr": tr}


def run_intents(cfg: nf.Config, intents=INTENTS) -> list[dict]:
    return [run_intent(cfg, it) for it in intents]


def _add(found: dict, rule_id: str, subject: str, facts: dict, evidence: list, intent_id: str | None = None):
    f = found.setdefault((rule_id, subject), Finding(rule_id, subject, facts))
    for e in evidence:
        if e and all(x["line"] != e["line"] for x in f.evidence):
            f.evidence.append(e)
    if intent_id and intent_id not in f.intents:
        f.intents.append(intent_id)


def _near_miss_snat(cfg: nf.Config, it: dict) -> nf.Rule | None:
    tr: nf.Trace = it["_tr"]
    for rule in cfg.tables.get("nat", {}).get("POSTROUTING", nf.Chain("", None)).rules:
        if rule.target in ("SNAT", "MASQUERADE") and rule.oif and not rule.oif[1] and tr.oif:
            pkt = nf.Packet(ipaddress.ip_address(it["src"]), ipaddress.ip_address(tr.dst_after), it["proto"],
                            tr.dport_after, it["iif"], rule.oif[0])
            if nf.matches(rule, pkt):
                return rule
    return None


def evaluate(cfg: nf.Config, results: list[dict] | None = None) -> list[Finding]:
    results = results if results is not None else run_intents(cfg)
    found: dict[tuple[str, str], Finding] = {}
    shadow = nf.shadowed(cfg)
    by_shadower: dict[int, list[nf.Rule]] = {}
    for dropped, shadower in shadow:
        by_shadower.setdefault(shadower.line, []).append(dropped)
    for line, dropped in by_shadower.items():
        sh = cfg.rule_at(line)
        facts = {"accepting_rule": sh.label, "shadowed_drops": len(dropped), "chain": sh.chain}
        _add(found, "NET-SHADOW-001", f"rule:{sh.label}", facts,
             [_ev(cfg, line, "accepts first")] + [_ev(cfg, d.line, "never matches") for d in dropped])
    for r in cfg.routes:
        if r.kind == "blackhole" and any(r.prefix.overlaps(ipaddress.ip_network(cfg.meta[k]))
                                         for k in ("pod_cidr", "svc_cidr") if k in cfg.meta):
            _add(found, "NET-ROUTE-001", f"route:{r.text}", {"route": r.text, "prefix": str(r.prefix)},
                 [_ev(cfg, r.line, "discards the range")])
    for it in results:
        tr: nf.Trace = it["_tr"]
        if it["ok"]:
            continue
        code = it["code"]
        if code == "leak":
            if tr.decided_line in by_shadower:
                for f in found.values():
                    if f.rule_id == "NET-SHADOW-001" and f.evidence[0]["line"] == tr.decided_line:
                        f.intents.append(it["id"])
                continue
            chain = cfg.tables["filter"]["FORWARD"]
            _add(found, "NET-ISO-001", f"intent:{it['id']}", {"flow": f"{it['src']} -> {it['dst']}:{it['dport']}",
                                                               "decided_by": "rule" if tr.decided_line else "policy"},
                 [_ev(cfg, tr.decided_line, "lets it through"), _ev(cfg, chain.line, "FORWARD policy")], it["id"])
        elif code == "route":
            route = cfg.route_at(tr.route_line) if tr.route_line else None
            subject = f"route:{route.text}" if route else f"intent:{it['id']}"
            facts = {"route": route.text if route else "none", "prefix": str(route.prefix) if route else ""}
            _add(found, "NET-ROUTE-001", subject, facts,
                 [_ev(cfg, tr.route_line, "route used")], it["id"])
        elif code == "snat":
            near = _near_miss_snat(cfg, it)
            subject = f"rule:{near.label}" if near else f"intent:{it['id']}"
            facts = {"out_interface": tr.oif, "source": it["src"],
                     "rule_says": near.oif[0] if near and near.oif else "no masquerade rule"}
            _add(found, "NET-SNAT-001", subject, facts,
                 [_ev(cfg, near.line if near else None, "masquerade rule that does not match"),
                  _ev(cfg, tr.route_line, "route to the uplink")], it["id"])
        elif code == "drop":
            chain = cfg.tables["filter"][tr.decided_hook.split("/")[1]]
            if it["tag"] == "dns":
                _add(found, "NET-DNS-001", f"dns:{tr.dst_after}",
                     {"dns_pod": tr.dst_after, "policy": chain.policy, "chain": chain.name},
                     [_ev(cfg, tr.decided_line or chain.line, "rule" if tr.decided_line else f"{chain.name} policy"),
                      _dnat_evidence(cfg, tr)], it["id"])
            else:
                _add(found, "NET-FLOW-001", f"intent:{it['id']}",
                     {"flow": f"{it['src']} -> {tr.dst_after}:{tr.dport_after}", "chain": chain.name},
                     [_ev(cfg, tr.decided_line or chain.line, "rule" if tr.decided_line else f"{chain.name} policy"),
                      _dnat_evidence(cfg, tr)], it["id"])
    mx, mx_line = cfg.sysctl.get(CT_MAX_KEY, (0, 0))
    cnt, cnt_line = cfg.sysctl.get(CT_COUNT_KEY, (0, 0))
    if mx and cnt / mx >= CT_ALERT:
        _add(found, "NET-CT-001", "sysctl:nf_conntrack_max",
             {"count": cnt, "max": mx, "percent": round(100 * cnt / mx)},
             [_ev(cfg, mx_line, "table size"), _ev(cfg, cnt_line, "entries in use")])
    for f in found.values():
        if not f.evidence:
            f.evidence.append(_ev(cfg, 1, "snapshot"))
    return sorted(found.values(), key=lambda f: (-f.priority, f.id))


def _chain_last_line(cfg: nf.Config, table: str, chain: str) -> int:
    c = cfg.tables[table][chain]
    return max([r.line for r in c.rules] or [c.line or 1])


def _in_pods(cfg: nf.Config, addr: str) -> bool:
    pod = cfg.meta.get("pod_cidr", "")
    return bool(pod) and ipaddress.ip_address(addr) in ipaddress.ip_network(pod)


def _cidr_of(cfg: nf.Config, addr: str) -> str:
    return cfg.meta["pod_cidr"] if _in_pods(cfg, addr) else f"{addr}/32"


def _dnat_evidence(cfg: nf.Config, tr: nf.Trace) -> dict | None:
    return _ev(cfg, next((s.line for s in tr.steps if s.action == "DNAT"), None), "service address translated to the pod")


def _comment(rule_id: str) -> str:
    return f'-m comment --comment "netreview {rule_id}" '


def make_edits(cfg: nf.Config, f: Finding, results: list[dict]) -> list[dict]:
    by_id = {r["id"]: r for r in results}
    edits: list[dict] = []
    if f.rule_id in ("NET-DNS-001", "NET-FLOW-001"):
        for iid in f.intents:
            it, tr = by_id[iid], by_id[iid]["_tr"]
            chain = tr.decided_hook.split("/")[1]
            who = f"-s {_cidr_of(cfg, it['src'])}" if _in_pods(cfg, it["src"]) else f"-i {it['iif']}"
            text = (f"-A {chain} {who} -d {tr.dst_after}/32 -p {it['proto']} -m {it['proto']} "
                    f"--dport {tr.dport_after} {_comment(f.rule_id)}-j ACCEPT")
            if tr.decided_line:
                edits.append({"op": "insert_before", "line": tr.decided_line, "text": text})
            else:
                edits.append({"op": "insert_after", "line": _chain_last_line(cfg, "filter", chain), "text": text})
    elif f.rule_id == "NET-SHADOW-001":
        line = f.evidence[0]["line"]
        rule = cfg.rule_at(line)
        edits = [{"op": "delete", "line": line, "text": rule.text},
                 {"op": "insert_after", "line": _chain_last_line(cfg, "filter", rule.chain), "text": rule.text}]
    elif f.rule_id == "NET-ISO-001":
        it = by_id[f.intents[0]]
        anchor = it["_tr"].decided_line or cfg.tables["filter"]["FORWARD"].rules[0].line
        chain = cfg.rule_at(anchor).chain
        edits = [{"op": "insert_before", "line": anchor,
                  "text": f"-A {chain} -s {it['src_net']} -d {it['dst_net']} {_comment(f.rule_id)}-j DROP"}]
    elif f.rule_id == "NET-ROUTE-001":
        route = cfg.route_at(f.evidence[0]["line"])
        edits = [{"op": "delete", "line": route.line, "text": route.text}]
    elif f.rule_id == "NET-SNAT-001":
        near = cfg.rule_at(next((e["line"] for e in f.evidence if e["role"].startswith("masquerade")), 0))
        if near:
            edits = [{"op": "replace", "line": near.line, "text": re.sub(r"-o \S+", f"-o {cfg.uplink}", near.text)}]
        else:
            pod = cfg.meta.get("pod_cidr", "10.244.0.0/16")
            edits = [{"op": "insert_after", "line": _chain_last_line(cfg, "nat", "POSTROUTING"),
                      "text": f"-A POSTROUTING -s {pod} ! -d {pod} -o {cfg.uplink} {_comment(f.rule_id)}-j MASQUERADE"}]
    elif f.rule_id == "NET-CT-001":
        mx, line = cfg.sysctl[CT_MAX_KEY]
        cnt = cfg.sysctl[CT_COUNT_KEY][0]
        new = math.ceil(cnt / CT_TARGET / 65536) * 65536
        edits = [{"op": "replace", "line": line, "text": f"{CT_MAX_KEY} = {new}"}]
    return edits


def apply_edits(text: str, edits: list[dict]) -> str:
    lines = text.splitlines()
    before: dict[int, list[str]] = {}
    after: dict[int, list[str]] = {}
    drop: set[int] = set()
    repl: dict[int, str] = {}
    for e in edits:
        n = e["line"]
        if not 1 <= n <= len(lines):
            raise nf.ConfigError(f"edit points at line {n}, outside the config")
        if e["op"] == "insert_before":
            before.setdefault(n, []).append(e["text"])
        elif e["op"] == "insert_after":
            after.setdefault(n, []).append(e["text"])
        elif e["op"] == "delete":
            drop.add(n)
        elif e["op"] == "replace":
            repl[n] = e["text"]
    out: list[str] = []
    for n, raw in enumerate(lines, 1):
        out += before.get(n, [])
        if n not in drop:
            out.append(repl.get(n, raw))
        out += after.get(n, [])
    return "\n".join(out) + "\n"


def diff_lines(cfg: nf.Config, edits: list[dict]) -> list[str]:
    out = []
    for e in edits:
        at = f"@@ line {e['line']} ({e['op'].replace('_', ' ')})"
        out.append(at)
        if e["op"] == "delete":
            out.append(f"- {e['text']}")
        elif e["op"] == "replace":
            out += [f"- {cfg.text_at(e['line']).strip()}", f"+ {e['text']}"]
        else:
            out.append(f"+ {e['text']}")
    return out


def _args(text: str) -> str:
    parts = text.split(None, 2)
    return parts[2] if len(parts) > 2 else ""


def _cmds(cfg: nf.Config, e: dict) -> tuple[list[str], list[str]]:
    n, op, text = e["line"], e["op"], e["text"]
    rule, route = cfg.rule_at(n), cfg.route_at(n)
    if route:
        return ([f"ip route del {text}"], [f"ip route add {text}"]) if op == "delete" else ([], [])
    if n in {ln for _, ln in cfg.sysctl.values()}:
        key = next(k for k, (_, ln) in cfg.sysctl.items() if ln == n)
        old = cfg.sysctl[key][0]
        new = text.split("=")[1].strip()
        return [f"sysctl -w {key}={new}"], [f"sysctl -w {key}={old}"]
    if rule:
        table, chain = rule.table, rule.chain
    else:
        table, chain = next((t, c.name) for t, cs in cfg.tables.items() for c in cs.values() if c.line == n)
    ch = cfg.tables[table][chain]
    ipt = f"iptables -t {table}"
    idx = ch.rules.index(rule) if rule in ch.rules else len(ch.rules) - 1
    new = _args(text)
    if op == "delete":
        return [f"{ipt} -D {chain} {_args(rule.text)}"], [f"{ipt} -I {chain} {idx + 1} {_args(rule.text)}"]
    if op == "replace":
        return [f"{ipt} -R {chain} {idx + 1} {new}"], [f"{ipt} -R {chain} {idx + 1} {_args(rule.text)}"]
    if op == "insert_before":
        return [f"{ipt} -I {chain} {idx + 1} {new}"], [f"{ipt} -D {chain} {new}"]
    append = idx >= len(ch.rules) - 1
    return [f"{ipt} -A {chain} {new}" if append else f"{ipt} -I {chain} {idx + 2} {new}"], [f"{ipt} -D {chain} {new}"]


def rollback_plan(cfg: nf.Config, f: Finding, edits: list[dict], results: list[dict]) -> dict:
    apply_cmds: list[str] = []
    undo_cmds: list[str] = []
    for e in edits:
        a, u = _cmds(cfg, e)
        apply_cmds += a
        undo_cmds = u + undo_cmds
    uses_ipt = any(c.startswith("iptables") for c in apply_cmds + undo_cmds)
    b = f"/var/backups/netreview-{f.id}"
    snapshot = [c for c, on in ((f"iptables-save > {b}.rules", uses_ipt),
                                (f"ip route show > {b}.routes", any(c.startswith("ip route") for c in apply_cmds)),
                                (f"sysctl -a 2>/dev/null | grep nf_conntrack > {b}.sysctl",
                                 any(c.startswith("sysctl") for c in apply_cmds))) if on]
    watchdog = f"systemd-run --on-active={WATCHDOG_SECONDS} --unit=netreview-revert-{f.id} sh -c '{'; '.join(undo_cmds)}'"
    probes = [f"probe {r['id']}: {r['proto']}/{r['dport']} {r['src']} -> {r['dst']} must be "
              f"{'allowed' if r['expect'] == 'allow' else 'denied'}"
              for r in results if r["id"] in f.intents or r["expect"] == "deny"]
    if f.rule_id == "NET-CT-001":
        probes.append("probe conntrack: conntrack -S shows insert_failed and drop at 0 after 60 seconds")
    return {"steps": ["1. Snapshot the current state", "2. Arm the auto-revert watchdog",
                      "3. Apply the change", "4. Run the probes", "5. Disarm the watchdog only if every probe passes"],
            "snapshot": snapshot, "watchdog": watchdog, "apply": apply_cmds, "probes": probes,
            "disarm": f"systemctl stop netreview-revert-{f.id}.timer", "rollback": undo_cmds,
            "revert_after_seconds": WATCHDOG_SECONDS}


def build_fix(text: str, cfg: nf.Config, f: Finding, results: list[dict]) -> dict:
    edits = make_edits(cfg, f, results)
    new_text = apply_edits(text, edits)
    new_cfg = nf.parse(new_text)
    new_results = run_intents(new_cfg)
    new_keys = {x.key for x in evaluate(new_cfg, new_results)}
    old_keys = {x.key for x in evaluate(cfg, results)}
    was_ok = {r["id"] for r in results if r["ok"]}
    regressions = sorted(r["id"] for r in new_results if r["id"] in was_ok and not r["ok"])
    extra_mb = 0
    reasons: list[str] = []
    if f.rule_id == "NET-CT-001":
        old_max = cfg.sysctl[CT_MAX_KEY][0]
        new_max = new_cfg.sysctl[CT_MAX_KEY][0]
        extra_mb = round((new_max - old_max) * CT_ENTRY_BYTES / (1024 * 1024))
        budget = round(cfg.mem_mb * MEM_BUDGET)
        if extra_mb > budget:
            reasons.append(f"table growth costs about {extra_mb} MB, over the {budget} MB budget "
                           f"({round(MEM_BUDGET * 100)}% of {cfg.mem_mb} MB); lower the established-connection "
                           "timeout or move load first")
    if regressions:
        reasons.append("the change breaks flows that work today: " + ", ".join(regressions))
    verified = f.key not in new_keys and new_keys <= old_keys
    return {"edits": edits, "diff": diff_lines(cfg, edits), "after_text": new_text, "verified": verified,
            "blast": {"regressions": regressions, "extra_mem_mb": extra_mb, "blocked": bool(reasons), "reasons": reasons,
                      "flows_checked": len(new_results), "flows_ok_after": sum(r["ok"] for r in new_results)},
            "rollback": rollback_plan(cfg, f, edits, results)}


def public(results: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k != "_tr"} for r in results]
