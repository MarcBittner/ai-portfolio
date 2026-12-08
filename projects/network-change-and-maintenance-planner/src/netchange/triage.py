"""On-call triage: parse mixed-vendor syslog, read optics and counters, test each cause hypothesis, cite the evidence."""

from __future__ import annotations

import re

from . import fabric as fb
from . import plan as pl

RX_LOW, TX_LOW = -9.0, -6.5
CAUSES = {
    "optic_degraded": "A transceiver is transmitting weakly (low transmit power) and needs replacing",
    "fiber_path": "The fibre path or a connector is losing light (transmit power normal, received power low)",
    "congestion": "The uplink is saturated; no hardware fault",
    "mtu_mismatch": "An MTU mismatch after a recent change",
    "expected_maintenance": "Expected: a planned change is running on this link",
    "noise": "Noise: a transient blip, nothing to do",
    "unknown": "No hypothesis is supported: escalate",
}
ACTIONS = {
    "optic_degraded": ("open_change", "Open change request: replace the transceiver"),
    "fiber_path": ("dispatch_tech", "Dispatch a data-centre technician: clean and inspect the patch path"),
    "congestion": ("capacity_ticket", "Open a capacity ticket for the leaf uplinks"),
    "mtu_mismatch": ("rollback_change", "Roll back the change that touched the MTU"),
}

SPEC = {
    "optic_degraded": [("leaf1", "spine2"), ("leaf6", "spine4")],
    "fiber_path": [("leaf3", "spine1"), ("leaf5", "spine3")],
    "congestion": [("leaf4", "spine1"), ("leaf4", "spine3")],
    "mtu_mismatch": [("leaf3", "spine2"), ("leaf6", "spine1")],
    "expected_maintenance": [("leaf6", "spine4"), ("leaf2", "spine3")],
    "noise": [("leaf2", "spine1"), ("leaf5", "spine2")],
}
GUIDED = ["optic_degraded-a", "mtu_mismatch-b", "expected_maintenance-a"]
NOISE_LINES = ["{t} {d} ntpd: synchronised to 10.0.0.1, stratum 2", "{t} {d} sshd: Accepted publickey for netops from 10.9.0.4"]


def _metrics(kind: str, v: int) -> dict:
    j = v * 0.3
    base = {"rx_leaf": -2.2 - j, "tx_leaf": -2.0 - j, "rx_spine": -2.4, "tx_spine": -2.1, "crc_per_min": [0, 0, 0, 0, 0, 0],
            "giants": 0, "queue_drops": 0, "util_pct": [22, 25, 24, 27, 26, 25]}
    if kind == "optic_degraded":
        base.update(tx_leaf=-8.1 - j, rx_spine=-9.8 - j, crc_per_min=[0, 2, 10, 38, 95, 210 + v * 40])
    elif kind == "fiber_path":
        base.update(rx_leaf=-10.4 - j, rx_spine=-9.6 - j, crc_per_min=[1, 4, 12, 40, 70, 130 + v * 20])
    elif kind == "congestion":
        base.update(util_pct=[78, 86, 91, 93, 92, 94 - v], queue_drops=1840 + v * 600)
    elif kind == "mtu_mismatch":
        base.update(giants=5200 + v * 900)
    elif kind == "expected_maintenance":
        base.update(crc_per_min=[0, 0, 3, 0, 0, 0])
    elif kind == "noise":
        base.update(crc_per_min=[0, 0, 3, 0, 1, 0])
    return {k: (round(x, 1) if isinstance(x, float) else x) for k, x in base.items()}


def _line(vendor: str, t: str, dev: str, port: int, state: str) -> str:
    n = pl.ifname(vendor, port)
    if vendor == "arista":
        return f"{t} {dev} Ebra: %LINEPROTO-5-UPDOWN: Line protocol on Interface {n}, changed state to {state}"
    if vendor == "juniper":
        return f"{t} {dev} mib2d[1234]: SNMP_TRAP_LINK_{state.upper()}: ifIndex 512, ifAdminStatus up(1), ifOperStatus {state}(2), ifName {n}"
    if vendor == "cisco":
        return f"{t} {dev} %ETHPORT-5-IF_{state.upper()}{'_LINK_FAILURE' if state == 'down' else ''}: Interface {n} is {state}"
    return f"{t} {dev} NOTICE swss#portsyncd: Port {n} oper state set from {'up' if state == 'down' else 'down'} to {state}"


_PATTERNS = [
    re.compile(r"^(?P<t>\S+ \S+ \S+) (?P<d>\S+) Ebra: %LINEPROTO-5-UPDOWN: Line protocol on Interface Ethernet(?P<p>\d+), changed state to (?P<s>up|down)$"),
    re.compile(r"^(?P<t>\S+ \S+ \S+) (?P<d>\S+) mib2d\[\d+\]: SNMP_TRAP_LINK_(?:UP|DOWN): .* ifOperStatus (?P<s>up|down)\(2\), ifName et-0/0/(?P<p>\d+)$"),
    re.compile(r"^(?P<t>\S+ \S+ \S+) (?P<d>\S+) %ETHPORT-5-IF_(?:UP|DOWN)\w*: Interface Ethernet1/(?P<p>\d+) is (?P<s>up|down)$"),
    re.compile(r"^(?P<t>\S+ \S+ \S+) (?P<d>\S+) NOTICE swss#portsyncd: Port Ethernet(?P<p>\d+) oper state set from \w+ to (?P<s>up|down)$"),
]


def parse_logs(lines: list[str]) -> dict:
    events, unparsed = [], 0
    for i, raw in enumerate(lines):
        for k, pat in enumerate(_PATTERNS):
            m = pat.match(raw)
            if m:
                port = int(m["p"]) // 8 if k == 3 else int(m["p"])
                events.append({"line": i, "time": m["t"].split()[-1], "device": m["d"], "port": port, "state": m["s"]})
                break
        else:
            unparsed += 1
    return {"events": events, "unparsed": unparsed}


def build_case(kind: str, variant: str) -> dict:
    v = "ab".index(variant)
    leaf, spine = SPEC[kind][v]
    lk = fb.LINKS[fb.link_id(leaf, spine)]
    lv, sv = fb.DEVICES[leaf]["vendor"], fb.DEVICES[spine]["vendor"]
    logs = [NOISE_LINES[0].format(t="Dec 08 03:30:02", d=leaf)]
    flaps = 3 if kind in ("optic_degraded", "fiber_path") else 4 if kind == "expected_maintenance" else 0
    for i in range(flaps):
        mm = 31 + 3 * i
        logs.append(_line(lv, f"Dec 08 03:{mm}:10", leaf, lk["leaf_port"], "down"))
        logs.append(_line(sv, f"Dec 08 03:{mm}:11", spine, lk["spine_port"], "down"))
        logs.append(_line(lv, f"Dec 08 03:{mm}:40", leaf, lk["leaf_port"], "up"))
    if kind in ("optic_degraded", "fiber_path"):
        logs.append(f"Dec 08 03:38:00 {leaf} WARN: {pl.ifname(lv, lk['leaf_port'])} FCS errors rising")
    if kind == "mtu_mismatch":
        logs.append(f"Dec 08 03:20:41 {leaf} WARN: {pl.ifname(lv, lk['leaf_port'])} received oversized frames, interface mtu 9100")
    logs.append(NOISE_LINES[1].format(t="Dec 08 03:41:15", d=spine))
    calendar = []
    if kind == "mtu_mismatch":
        calendar.append({"id": "CHG-4412", "device": leaf, "start": "02:30", "end": "03:18", "what": f"MTU profile update on {leaf} fabric ports"})
    if kind == "expected_maintenance":
        calendar.append({"id": "CHG-4420", "device": spine, "start": "03:15", "end": "04:15", "what": f"{fb.DEVICES[spine]['nos']} upgrade of {spine}"})
    calendar.append({"id": "CHG-4399", "device": "border1", "start": "01:00", "end": "01:30", "what": "Route-map tidy on border1"})
    alert = {"mtu_mismatch": "Application errors between two GPU racks", "congestion": "Training job step time up 30%", "noise": "Single CRC alert"}.get(
        kind, "Packet loss and flapping on a fabric link")
    return {"id": f"{kind}-{variant}", "label": kind, "link": lk["id"], "leaf": leaf, "spine": spine, "now": "03:42", "alert": f"{alert}: {leaf} to {spine}",
            "logs": logs, "metrics": _metrics(kind, v), "calendar": calendar, "guided": f"{kind}-{variant}" in GUIDED}


CASES = {c["id"]: c for c in (build_case(k, x) for k in SPEC for x in "ab")}


def resolve(case: dict, ref: str) -> dict | None:
    kind, _, key = ref.partition(":")
    if kind == "log" and key.isdigit() and int(key) < len(case["logs"]):
        return {"ref": ref, "text": case["logs"][int(key)]}
    if kind == "metric" and key in case["metrics"]:
        return {"ref": ref, "name": key, "value": case["metrics"][key], "link": case["link"]}
    if kind == "change":
        row = next((c for c in case["calendar"] if c["id"] == key), None)
        return {"ref": ref, **row} if row else None
    return fb.resolve_ref(ref)


def _active(case: dict) -> list[dict]:
    now = fb.hm(case["now"])
    return [c for c in case["calendar"] if c["device"] in (case["leaf"], case["spine"]) and fb.hm(c["start"]) <= now <= fb.hm(c["end"])]


def _hyp(hid: str, verdict: str, why: str, evidence: list[str]) -> dict:
    return {"id": hid, "title": CAUSES[hid], "verdict": verdict, "why": why, "evidence": evidence}


def investigate(case: dict) -> dict:
    m, lk = case["metrics"], fb.LINKS[case["link"]]
    parsed = parse_logs(case["logs"])
    flaps = [e for e in parsed["events"] if e["state"] == "down" and e["device"] == case["leaf"] and e["port"] == lk["leaf_port"]]
    flap_refs = [f"log:{e['line']}" for e in flaps]
    crc = m["crc_per_min"]
    crc_rising = crc[-1] >= 20 and crc[-1] >= 3 * max(crc[0], 1)
    active = _active(case)
    steps = [
        {"tool": "parse_logs", "args": f"{len(case['logs'])} lines, {len({fb.DEVICES[case['leaf']]['vendor'], fb.DEVICES[case['spine']]['vendor']})} vendor format(s)",
         "result": f"{len(parsed['events'])} link events, {len(flaps)} flap(s) on {case['link']}, {parsed['unparsed']} line(s) not link events", "evidence": flap_refs[:3]},
        {"tool": "read_optics", "args": case["link"], "result": f"leaf tx {m['tx_leaf']} rx {m['rx_leaf']} dBm; spine tx {m['tx_spine']} rx {m['rx_spine']} dBm",
         "evidence": [f"metric:{k}" for k in ("tx_leaf", "rx_leaf", "tx_spine", "rx_spine")]},
        {"tool": "read_counters", "args": case["link"], "result": f"CRC/min {crc}; giants {m['giants']}; queue drops {m['queue_drops']}; util% {m['util_pct']}",
         "evidence": ["metric:crc_per_min", "metric:giants", "metric:queue_drops", "metric:util_pct"]},
        {"tool": "check_change_calendar", "args": f"{case['leaf']}, {case['spine']} at {case['now']}",
         "result": f"{len(active)} active change(s); {len(case['calendar'])} on the calendar", "evidence": [f"change:{c['id']}" for c in case["calendar"] if c["device"] in (case["leaf"], case["spine"])]},
    ]
    tx_low = [k for k in ("tx_leaf", "tx_spine") if m[k] < TX_LOW]
    rx_low = [k for k in ("rx_leaf", "rx_spine") if m[k] < RX_LOW]
    h = []
    if active and flaps:
        h.append(_hyp("expected_maintenance", "supported", f"{active[0]['id']} ({active[0]['what']}) is active at {case['now']} and the link flapped {len(flaps)} times", [f"change:{active[0]['id']}"] + flap_refs[:2]))
    else:
        h.append(_hyp("expected_maintenance", "refuted", "no active change window covers this link", [f"change:{c['id']}" for c in case["calendar"]][:1]))
    if crc_rising and tx_low:
        h.append(_hyp("optic_degraded", "supported", f"CRC errors rising to {crc[-1]}/min and {tx_low[0]} is {m[tx_low[0]]} dBm, below {TX_LOW}", ["metric:crc_per_min", f"metric:{tx_low[0]}"] + flap_refs[:1]))
    else:
        h.append(_hyp("optic_degraded", "refuted", "no transmitter below its low-power threshold or CRC is not rising", ["metric:tx_leaf", "metric:tx_spine"]))
    if crc_rising and rx_low and not tx_low:
        h.append(_hyp("fiber_path", "supported", f"both transmitters are healthy but {', '.join(rx_low)} are below {RX_LOW} dBm and CRC is rising: light is lost in the path", ["metric:crc_per_min"] + [f"metric:{k}" for k in rx_low]))
    else:
        h.append(_hyp("fiber_path", "refuted", "a transmitter is weak, or received power is in range, or CRC is flat", ["metric:rx_leaf", "metric:rx_spine"]))
    if min(m["util_pct"][-3:]) >= 85 and m["queue_drops"] > 0 and not crc_rising:
        h.append(_hyp("congestion", "supported", f"uplink at {m['util_pct'][-1]}% with {m['queue_drops']} queue drops and no CRC errors", ["metric:util_pct", "metric:queue_drops"]))
    else:
        h.append(_hyp("congestion", "refuted", f"utilisation {m['util_pct'][-1]}% or no queue drops", ["metric:util_pct", "metric:queue_drops"]))
    recent = [c for c in case["calendar"] if c["device"] in (case["leaf"], case["spine"]) and 0 <= fb.hm(case["now"]) - fb.hm(c["end"]) <= 90]
    if m["giants"] > 0 and not crc_rising and recent:
        h.append(_hyp("mtu_mismatch", "supported", f"{m['giants']} oversized frames, CRC clean, and {recent[0]['id']} ({recent[0]['what']}) ended {fb.hm(case['now']) - fb.hm(recent[0]['end'])} min ago", ["metric:giants", f"change:{recent[0]['id']}"]))
    else:
        h.append(_hyp("mtu_mismatch", "refuted", "no oversized frames, or no recent change on either end", ["metric:giants"]))
    if sum(crc) <= 5 and len(flaps) < 2 and not active and not tx_low and not rx_low and m["queue_drops"] == 0 and m["giants"] == 0:
        h.append(_hyp("noise", "supported", f"{sum(crc)} CRC error(s) in 6 minutes, {len(flaps)} flap(s), optics and counters in range", ["metric:crc_per_min", "metric:tx_leaf", "metric:rx_leaf"]))
    else:
        h.append(_hyp("noise", "refuted", "errors, flaps, a change window or an out-of-range reading rules out a blip", ["metric:crc_per_min"]))
    sup = [x for x in h if x["verdict"] == "supported"]
    cause = sup[0]["id"] if len(sup) == 1 else "unknown"
    action = None
    if cause in ACTIONS:
        kind, label = ACTIONS[cause]
        args = {"link": case["link"]} if cause == "optic_degraded" else {"change": recent[0]["id"]} if cause == "mtu_mismatch" else {"link": case["link"]}
        action = {"kind": kind, "label": label, "args": args, "mutating": True}
    return {"case": case["id"], "alert": case["alert"], "steps": steps, "hypotheses": h, "cause": cause, "cause_title": CAUSES[cause],
            "evidence": sorted({e for x in sup for e in x["evidence"]}) if sup else [], "action": action,
            "draft_change": ({"kind": "replace_optic", "targets": [case["link"]], "start": "14:00", "title": f"Replace failing transceiver on {case['leaf']} to {case['spine']}"}
                             if cause == "optic_degraded" else None)}


def findings(case: dict) -> list[str]:
    """Plain-language readings of the telemetry, computed by code with the same thresholds the hypothesis tests use."""
    m = case["metrics"]
    crc = m["crc_per_min"]
    rising = crc[-1] >= 20 and crc[-1] >= 3 * max(crc[0], 1)
    flaps = sum(1 for e in parse_logs(case["logs"])["events"] if e["state"] == "down" and e["device"] == case["leaf"])
    active, now = _active(case), fb.hm(case["now"])
    recent = [c for c in case["calendar"] if c["device"] in (case["leaf"], case["spine"]) and 0 <= now - fb.hm(c["end"]) <= 90]
    return [
        "a transmitter is weak: its transmit power is LOW" if any(m[k] < TX_LOW for k in ("tx_leaf", "tx_spine")) else "transmit power is normal on both ends",
        "received power is LOW" if any(m[k] < RX_LOW for k in ("rx_leaf", "rx_spine")) else "received power is normal",
        "CRC errors are rising fast" if rising else "CRC errors are flat or near zero",
        f"the link flapped {flaps} time(s)",
        "oversized frames are being dropped" if m["giants"] else "no oversized frames",
        "the uplink is saturated with queue drops" if min(m["util_pct"][-3:]) >= 85 and m["queue_drops"] else "no saturation",
        f"a planned change is running on this link now: {active[0]['what']}" if active else
        (f"a change on this link ended {now - fb.hm(recent[0]['end'])} minutes ago: {recent[0]['what']}" if recent else "no planned or recent change on this link"),
    ]


def facts(case: dict, res: dict) -> str:
    m = case["metrics"]
    return (f"alert on {case['link']}; tested cause: {res['cause_title']}; evidence items {len(res['evidence'])}; "
            f"CRC errors {m['crc_per_min'][-1]} per minute; utilisation {m['util_pct'][-1]} percent")


def template(case: dict, res: dict) -> str:
    return f"{case['link']}: {res['cause_title']}. {len(res['evidence'])} piece(s) of evidence support it." if res["cause"] != "unknown" else \
        f"{case['link']}: no hypothesis is supported by the evidence; escalate to the network on-call."
