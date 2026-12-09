"""Host-sensor triage: raw eBPF-style events in, one prioritized inbox item with an owner out."""

from __future__ import annotations

NAME = "host-sensor-triage-inbox"
TITLE = "Host sensor events to a triaged inbox"
TAGLINE = "Raw eBPF-style host events are grouped into one inbox item. A model proposes severity, affected hosts and owner; code re-derives all three from detection rules and the host inventory before anything is routed."
INPUT_LABEL = "Sensor events (one alert group)"
PLAN_LABEL = "Dispatch and closure workflow"
APPROVE_LABEL = "Route it (simulated)"
MAX_TOKENS = 200
Rejected = type("Rejected", (Exception,), {})

HOSTS = {  # host -> (role, kernel, sensor probes available)
    "h-ord-14": ("hypervisor", "6.1", {"exec", "connect", "modload", "setuid"}),
    "h-iad-07": ("edge-worker", "6.1", {"exec", "connect", "modload", "setuid"}),
    "h-iad-09": ("edge-worker", "6.1", {"exec", "connect", "modload", "setuid"}),
    "h-ams-02": ("edge-worker", "5.10", {"exec", "modload"}),
}
OWNER = {"hypervisor": "virt-security", "edge-worker": "platform-hosts"}
SHELLS = {"/bin/sh", "/bin/bash", "/usr/bin/dash"}
STAGING = ("/tmp/", "/dev/shm/")
ALLOWED_DST = {"10.0.0.0/8 internal", "198.51.100.10"}
SIGNED_DEPLOYERS = {"deploy-agent"}
SEV_ORDER = {"noise": 0, "p3": 1, "p2": 2, "p1": 3}
ACTION = {"p1": "page", "p2": "ticket", "p3": "ticket", "noise": "suppress"}


def _ev(i, host, sensor, proc, parent, detail):
    return {"id": i, "host": host, "sensor": sensor, "proc": proc, "parent": parent, "detail": detail}


def _case(cid, title, blurb, events, guided=False):
    lines = [f"{e['id']}  {e['host']:9} {e['sensor']:8} {e['proc']:22} parent={e['parent']:14} {e['detail']}" for e in events]
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "events": events, "body": "\n".join(lines)}


CASES = [
    _case("shell-in-jailer", "A shell inside the VM jailer", "The process that sandboxes customer micro-VMs starts a shell on a hypervisor host.",
          [_ev("e1", "h-ord-14", "exec", "/bin/sh", "firecracker-jailer", "argv: sh -c id"),
           _ev("e2", "h-ord-14", "connect", "/usr/bin/curl", "sh", "dst 198.51.100.10:443")], guided=True),
    _case("staged-download", "Download, then call out", "A binary is run from /tmp on one worker; another worker connects to the same unknown address.",
          [_ev("e3", "h-iad-07", "exec", "/tmp/.x", "bash", "argv: /tmp/.x -d"),
           _ev("e4", "h-iad-07", "connect", "/tmp/.x", "bash", "dst 203.0.113.9:4444"),
           _ev("e5", "h-iad-09", "connect", "/usr/bin/ssh", "sshd", "dst 203.0.113.9:4444")]),
    _case("signed-module-load", "Kernel module from the deploy agent", "A module is loaded by the signed deploy agent during a rollout.",
          [_ev("e6", "h-iad-07", "modload", "/sbin/insmod", "deploy-agent", "module nf_tables_fly signed=yes")]),
    _case("blind-spot", "Lone exec on an old kernel", "A binary runs from /dev/shm on a host whose kernel has no connect probe.",
          [_ev("e7", "h-ams-02", "exec", "/dev/shm/job", "cron", "argv: /dev/shm/job")]),
    _case("heartbeats", "Only heartbeats", "Sensor heartbeats and one allowed outbound call. Nothing fired.",
          [_ev("e8", "h-iad-09", "connect", "/usr/bin/curl", "agent", "dst 198.51.100.10:443")]),
]
ABSTAIN = {"heartbeats": "no detection matched; the only outbound call goes to an allowed address"}


def hits(case: dict) -> list[dict]:
    ev = case["events"]
    out = []
    for e in ev:
        if e["sensor"] == "exec" and e["parent"].startswith("firecracker") and e["proc"] in SHELLS:
            out.append({"sev": "p1", "rule": "shell spawned by the VM jailer", "events": [e["id"]]})
        if e["sensor"] == "modload" and e["parent"] in SIGNED_DEPLOYERS and "signed=yes" in e["detail"]:
            out.append({"sev": "noise", "rule": "module loaded by the signed deploy agent", "events": [e["id"]]})
        if e["sensor"] == "exec" and (e["proc"].startswith(STAGING) or "/dev/shm/" in e["detail"]):
            outs = [x for x in ev if x["sensor"] == "connect" and not any(a in x["detail"] for a in ("198.51.100.10", "10."))]
            if outs:
                out.append({"sev": "p2", "rule": "binary run from a staging path plus an unknown outbound call",
                            "events": [e["id"]] + [x["id"] for x in outs]})
            else:
                out.append({"sev": "p3", "rule": "binary run from a staging path, no corroboration", "events": [e["id"]]})
    return out


def truth(case: dict) -> dict | None:
    h = hits(case)
    if not h:
        return None
    top = max(h, key=lambda x: SEV_ORDER[x["sev"]])
    evs = {e["id"]: e for e in case["events"]}
    hosts = sorted({evs[i]["host"] for i in top["events"]})
    gaps = sorted({f"{x['host']} kernel {HOSTS[x['host']][1]} has no connect probe" for x in case["events"]
                   if "connect" not in HOSTS[x["host"]][2]})
    return {"severity": top["sev"], "rule": top["rule"], "events": top["events"], "hosts": hosts,
            "owner": OWNER[HOSTS[hosts[0]][0]], "gaps": gaps}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    return {"severity": t["severity"], "cited_events": t["events"], "affected_hosts": t["hosts"], "owner": t["owner"],
            "action": ACTION[t["severity"]], "summary": t["rule"] + (" (coverage gap: " + "; ".join(t["gaps"]) + ")" if t["gaps"] else "")}


def prompt(case: dict) -> tuple[str, str]:
    return ("You triage host security sensor events. Reply with one JSON object only: "
            '{"severity":"p1|p2|p3|noise","cited_events":[event ids],"affected_hosts":[hosts],"owner":"virt-security|platform-hosts",'
            '"action":"page|ticket|suppress","summary":str}. p1 pages. Hypervisor hosts belong to virt-security, edge workers to platform-hosts.',
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    ids = {e["id"] for e in case["events"]}
    cited = p.get("cited_events")
    chk("cited events exist", isinstance(cited, list) and cited and set(cited) <= ids, f"cited {cited!r}; this group has {sorted(ids)}")
    chk("a rule matches", t is not None, "no detection rule matches this group" if t is None else f"rule: {t['rule']}")
    chk("severity re-derived", p.get("severity") == t["severity"], f"rules give {t['severity']}; proposal says {p.get('severity')}")
    chk("cited events are the triggering events", sorted(cited) == sorted(t["events"]), f"rule fired on {t['events']}; proposal cites {cited}")
    chk("affected hosts", sorted(p.get("affected_hosts") or []) == t["hosts"], f"events live on {t['hosts']}; proposal says {p.get('affected_hosts')}")
    chk("owner from the host inventory", p.get("owner") == t["owner"], f"{t['hosts'][0]} is a {HOSTS[t['hosts'][0]][0]}, owned by {t['owner']}; proposal says {p.get('owner')}")
    chk("action fits severity", p.get("action") == ACTION[t["severity"]], f"{t['severity']} means {ACTION[t['severity']]}; proposal says {p.get('action')}")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    note = f" Sensor gap noted: {'; '.join(t['gaps'])}." if t["gaps"] else ""
    return {"checks": checks, "summary": f"{t['severity']} to {t['owner']}: {t['rule']}.{note}", "gaps": t["gaps"]}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    s = p["severity"]
    steps = {"p1": [f"page {p['owner']} on-call now with events {', '.join(p['cited_events'])}",
                    "isolate the host from new customer VM placement (drain, do not reboot: keep evidence)",
                    f"snapshot sensor buffers and the jailer audit log for {', '.join(p['affected_hosts'])}"],
             "p2": [f"open a ticket for {p['owner']} with the events attached",
                    f"hunt the same destination across the fleet; hosts found so far: {', '.join(p['affected_hosts'])}"],
             "p3": [f"open a low-priority ticket for {p['owner']}", "re-check after the next sensor update"],
             "noise": ["suppress for 24 h with the rule id as the reason; keep the event in the SIEM"]}[s]
    steps.append("closure: the detection fires again on a replay of these events after the fix, or the rule is tuned with a test")
    if result["gaps"]:
        steps.append("coverage ticket: " + "; ".join(result["gaps"]))
    return steps


BAD_PROPOSALS = [
    {"id": "downgrade-jailer-shell", "case": "shell-in-jailer", "title": "Call the jailer shell p3",
     "proposal": {"severity": "p3", "cited_events": ["e1"], "affected_hosts": ["h-ord-14"], "owner": "virt-security", "action": "ticket", "summary": "probably debugging"}},
    {"id": "invented-event", "case": "staged-download", "title": "Cites an event that is not in the group",
     "proposal": {"severity": "p2", "cited_events": ["e3", "e99"], "affected_hosts": ["h-iad-07", "h-iad-09"], "owner": "platform-hosts", "action": "ticket", "summary": "staged binary"}},
    {"id": "wrong-owner", "case": "shell-in-jailer", "title": "Routes a hypervisor alert to the wrong team",
     "proposal": {"severity": "p1", "cited_events": ["e1"], "affected_hosts": ["h-ord-14"], "owner": "platform-hosts", "action": "page", "summary": "shell in jailer"}},
    {"id": "miss-second-host", "case": "staged-download", "title": "Misses the second affected host",
     "proposal": {"severity": "p2", "cited_events": ["e3", "e4", "e5"], "affected_hosts": ["h-iad-07"], "owner": "platform-hosts", "action": "ticket", "summary": "staged binary"}},
    {"id": "page-noise", "case": "signed-module-load", "title": "Page on a signed deploy module load",
     "proposal": {"severity": "p1", "cited_events": ["e6"], "affected_hosts": ["h-iad-07"], "owner": "platform-hosts", "action": "page", "summary": "module load"}},
]

README = {
    "blurb": "Host sensors (eBPF-style: process starts, outbound connections, module loads) produce a stream of raw events. This page takes one alert group at a time and produces one inbox item: severity, the events that justify it, the hosts affected, the owning team and the next steps. A model proposes the item; code re-derives every field from the detection rules and the host inventory and rejects a proposal that disagrees. Routing is simulated.",
    "try": [
        "**A shell inside the VM jailer.** Press \"Run it\": severity p1, page the virtualization security team, with the drain-and-snapshot steps. Press \"Route it (simulated)\".",
        "**Download, then call out.** Two workers, one unknown destination: the item lists both hosts, not just the first.",
        "**Signed module load.** Suppressed as noise with the rule id as the reason.",
        "**Lone exec on an old kernel.** Low severity plus a coverage ticket: that kernel has no connect probe, so absence of a network event proves nothing.",
        "**Bad proposals.** Five wrong inbox items (downgrade, invented event id, wrong owner, missed host, paging on noise). Each is rejected with the reason.",
    ],
    "why": [
        "Detection stays deterministic and testable; the model's job is the write-up, and a write-up that contradicts the rules never reaches a human.",
        "Every cited event id is checked against the group, so a model cannot cite evidence that does not exist.",
        "Sensor coverage gaps are reported, because a quiet host on a kernel without a probe is not a clean host.",
    ],
    "tech": [
        "**Rules** (`domain.py`): shell spawned by the jailer is p1; a binary run from /tmp or /dev/shm with an unknown outbound call is p2, without one p3; a module load by the signed deploy agent is noise.",
        "**Inventory:** four synthetic hosts with a role, kernel version and the probes that kernel supports; the role decides the owning team.",
        "**Verifier:** cited ids exist, a rule matches, severity, triggering events, affected hosts, owner and action all equal the re-derived values.",
    ],
}
