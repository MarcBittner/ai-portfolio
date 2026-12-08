"""Synthetic incidents: 120 one-minute samples per tag, regenerated from (scenario, seed)."""
from __future__ import annotations

import copy
import math
import random

from . import fabric, impact, topology

N = 120
START_MIN = 9 * 60

METRICS = {
    "rx_dbm": ("dBm", "optical receive power", "optic", -2.2, 0.08, -6.0, None, "FAB-OPT/3.1"),
    "crc_ppm": ("ppm", "frame error rate", "errors", 0.6, 0.15, None, 10.0, "FAB-GEN/3.1"),
    "util_pct": ("%", "link utilisation", "util", 55.0, 1.5, None, 85.0, "FAB-ECMP/3.1"),
    "pfc_pps": ("pps", "PFC pause rate", "pfc", 12.0, 2.0, None, 500.0, "FAB-ECMP/3.2"),
    "flaps": ("flaps/min", "carrier flaps", "flaps", 0.0, 0.0, None, 0.0, "FAB-FLAP/3.1"),
}

DISTRACTORS = [
    ("SP-2", "info", "Nightly switch configuration backup completed"),
    ("LF-1", "info", "NetBox sync finished: 0 changes, 3 interfaces refreshed"),
    ("SP-1", "info", "Telemetry collector restarted, 45 s gap back-filled"),
    ("GN-02", "info", "Driver inventory scan completed"),
]
CHANGE_KINDS = ("firmware_push", "config_change", "rack_workorder")


def hhmm(t: int) -> str:
    m = START_MIN + t
    return f"{m // 60 % 24:02d}:{m % 60:02d}"


def _tag(link: str, metric: str, nom: float | None = None) -> dict:
    unit, desc, kind, n0, sd, lo, hi, ref = METRICS[metric]
    return {"id": f"{link}.{metric}", "link": link, "metric": metric, "unit": unit, "desc": desc, "kind": kind,
            "nom": n0 if nom is None else nom, "sd": sd, "lo": lo, "hi": hi, "limit_ref": ref}


def _ramp(i: int, t0: int, dur: int, amp: float) -> float:
    if i < t0:
        return 0.0
    return amp * min(1.0, (i - t0) / dur) if dur > 0 else amp


def _pick(rng: random.Random, mag: int, seq: list):
    return seq[0] if mag == 1 else rng.choice(seq)


def _job(jid: str, leaf: str) -> dict:
    hosts = fabric.hosts_of(leaf) + fabric.hosts_of(fabric.next_leaf(leaf))
    return {"id": jid, "hosts": hosts, "gpus": len(hosts) * fabric.GPUS_PER_HOST}


def _sc_optic(rng, mag):
    leaf = _pick(rng, mag, ["LF-2", "LF-1", "LF-3", "LF-4"])
    spine = _pick(rng, mag, ["SP-1", "SP-2"])
    link, sib = f"{leaf}~{spine}", fabric.sibling(f"{leaf}~{spine}")
    host = f"{fabric.hosts_of(leaf)[0]}~{leaf}"
    d, span = rng.randint(46, 56), 70
    rx_amp = 5.2 if mag == 1 else rng.uniform(4.4, 6.0)
    crc_amp = 380.0 if mag == 1 else rng.uniform(260, 460)

    def crc(i):
        x = min(1.0, max(0.0, (i - d) / span))
        return crc_amp * (math.exp(3.5 * x) - 1) / (math.exp(3.5) - 1)
    tags = [(_tag(link, "crc_ppm"), crc), (_tag(link, "rx_dbm"), lambda i: -_ramp(i, d, span, rx_amp)),
            (_tag(link, "util_pct"), None), (_tag(sib, "rx_dbm"), None), (_tag(sib, "crc_ppm"), None),
            (_tag(host, "crc_ppm"), None)]
    return {"alarm": f"{link}.crc_ppm", "tags": tags, "events": [], "key_t": d, "job": _job("train-llm-70b", leaf)}


def _sc_flap(rng, mag):
    leaf = _pick(rng, mag, ["LF-3", "LF-1", "LF-2", "LF-4"])
    a, b = fabric.hosts_of(leaf)
    link, peer = f"{a}~{leaf}", f"{b}~{leaf}"
    o = rng.randint(64, 74)
    k = 7 if mag == 1 else rng.randint(6, 9)
    mins = sorted(rng.sample(range(o, o + 44), k))
    nfl = {m: rng.choice([1, 1, 2]) for m in mins}
    spike = {m: rng.uniform(40, 120) for m in mins}
    tags = [(_tag(link, "flaps"), lambda i: float(nfl.get(i, 0))),
            (_tag(link, "crc_ppm"), lambda i: spike.get(i, 8.0 if i - 1 in spike else 0.0)),
            (_tag(link, "util_pct"), lambda i: -35.0 if i in nfl else 0.0),
            (_tag(peer, "flaps"), None), (_tag(peer, "crc_ppm"), None)]
    return {"alarm": f"{link}.flaps", "tags": tags, "events": [], "key_t": o, "job": _job("train-llm-70b", leaf)}


def _sc_ecmp(rng, mag):
    leaf = _pick(rng, mag, ["LF-1", "LF-2", "LF-3", "LF-4"])
    spine = _pick(rng, mag, ["SP-1", "SP-2"])
    hot, cold = f"{leaf}~{spine}", fabric.sibling(f"{leaf}~{spine}")
    o = rng.randint(60, 80)
    up = 43.0 if mag == 1 else rng.uniform(35, 43)
    down = 42.0 if mag == 1 else rng.uniform(36, 44)
    pfc = 900.0 if mag == 1 else rng.uniform(600, 1000)
    tags = [(_tag(hot, "util_pct", 54.0), lambda i: _ramp(i, o, 4, up)),
            (_tag(cold, "util_pct", 56.0), lambda i: -_ramp(i, o, 4, down)),
            (_tag(hot, "pfc_pps"), lambda i: _ramp(i, o, 6, pfc)),
            (_tag(hot, "crc_ppm"), None), (_tag(cold, "crc_ppm"), None)]
    ev = [(o - 1, leaf, "job_start", "Job train-moe-13 started: 32 GPUs, all-to-all traffic pattern")]
    return {"alarm": f"{hot}.util_pct", "tags": tags, "events": ev, "key_t": o, "job": _job("train-moe-13", leaf)}


def _sc_firmware(rng, mag):
    leaf = _pick(rng, mag, ["LF-4", "LF-1", "LF-2", "LF-3"])
    peer = fabric.next_leaf(leaf)
    o = rng.randint(62, 80)
    amps = [140.0, 120.0, 90.0] if mag == 1 else [rng.uniform(70, 160) for _ in range(3)]
    links = [f"{leaf}~SP-1", f"{leaf}~SP-2", f"{fabric.hosts_of(leaf)[0]}~{leaf}"]
    tags = [(_tag(lk, "crc_ppm"), lambda i, amp=amp: _ramp(i, o, 1, amp)) for lk, amp in zip(links, amps, strict=True)]
    tags += [(_tag(f"{peer}~SP-1", "crc_ppm"), None), (_tag(links[0], "rx_dbm"), None), (_tag(links[0], "util_pct"), None)]
    ev = [(o - 1, leaf, "firmware_push",
           f"CHG-2291: firmware {fabric.FIRMWARE_TARGET} -> 4.32.0 on {leaf}, rollout wave 2 of 3 by pipeline net-rollout")]
    return {"alarm": f"{links[0]}.crc_ppm", "tags": tags, "events": ev, "key_t": o, "job": _job("train-llm-70b", leaf),
            "observed_firmware": {leaf: "4.32.0"}}


def _sc_cable(rng, mag):
    leaf = _pick(rng, mag, ["LF-3", "LF-1", "LF-2", "LF-4"])
    dest = fabric.next_leaf(leaf)
    host = fabric.hosts_of(leaf)[1]
    o = rng.randint(62, 80)
    up = 43.0 if mag == 1 else rng.uniform(36, 45)
    l1, l2 = f"{leaf}~SP-1", f"{leaf}~SP-2"
    tags = [(_tag(l1, "util_pct", 48.0), lambda i: _ramp(i, o, 3, up)),
            (_tag(l2, "util_pct", 50.0), lambda i: _ramp(i, o, 3, up - 2)),
            (_tag(f"{dest}~SP-1", "util_pct", 52.0), lambda i: _ramp(i, o, 3, 26.0)),
            (_tag(l1, "pfc_pps"), lambda i: _ramp(i, o, 6, 150.0)),
            (_tag(l1, "crc_ppm"), None)]
    ev = [(o - 2, leaf, "rack_workorder",
           f"Work order WO-5530 closed: cable tidy in rack {fabric.declared()['devices'][leaf]['rack']} "
           f"({leaf}, {', '.join(fabric.hosts_of(leaf))})")]
    port = "Eth1/3"
    return {"alarm": f"{l1}.util_pct", "tags": tags, "events": ev, "key_t": o, "job": _job("train-llm-70b", leaf),
            "moves": {f"{host}~{leaf}": (f"{dest}:{port}", f"{host}:eth0")}}


def _sc_maint(rng, mag):
    leaf = _pick(rng, mag, ["LF-3", "LF-1", "LF-2", "LF-4"])
    spine = _pick(rng, mag, ["SP-2", "SP-1"])
    link, sib = f"{leaf}~{spine}", fabric.sibling(f"{leaf}~{spine}")
    o = rng.randint(60, 80)
    w0, w1 = o - 10, N + 5
    tags = [(_tag(link, "rx_dbm"), lambda i: -37.8 if i >= o + 6 else 0.0),
            (_tag(link, "util_pct", 52.0), lambda i: -52.0 * min(1.0, max(0.0, (i - o) / 6))),
            (_tag(sib, "util_pct", 48.0), lambda i: 22.0 * min(1.0, max(0.0, (i - o) / 6))),
            (_tag(link, "crc_ppm"), None), (_tag(sib, "crc_ppm"), None)]
    ev = [(w0, link, "maintenance_window", f"WO-4412 optic swap on {link}, approved window {hhmm(w0)}-{hhmm(w1)}")]
    return {"alarm": f"{link}.rx_dbm", "tags": tags, "events": ev, "key_t": o, "job": _job("train-llm-70b", leaf),
            "windows": {link: {"wo": "WO-4412", "window": [w0, w1]}}, "down": [link]}


SCENARIOS = {
    "optic-degradation": (_sc_optic, "optic_degradation"),
    "link-flapping": (_sc_flap, "link_flap"),
    "ecmp-imbalance": (_sc_ecmp, "ecmp_imbalance"),
    "firmware-regression": (_sc_firmware, "firmware_regression"),
    "miswired-cable": (_sc_cable, "topology_drift"),
    "planned-maintenance": (_sc_maint, "planned_maintenance"),
}
GUIDED = ["optic-degradation", "miswired-cable", "planned-maintenance"]
NO_ACTION = {"planned_maintenance"}


def _first_violation(x, spec):
    for i, v in enumerate(x):
        if (spec["hi"] is not None and v > spec["hi"]) or (spec["lo"] is not None and v < spec["lo"]):
            return i
    return None


def _series(rng, spec, shape, noisef):
    clean, noisy = [], []
    for i in range(N):
        v = spec["nom"] + (shape(i) if shape else 0.0)
        if spec["metric"] != "rx_dbm":
            v = max(0.0, v)
        if spec["metric"] == "util_pct":
            v = min(100.0, v)
        clean.append(round(v, 3))
        w = v + rng.gauss(0, spec["sd"] * noisef)
        if spec["metric"] != "rx_dbm":
            w = max(0.0, w)
        if spec["metric"] == "util_pct":
            w = min(100.0, w)
        noisy.append(round(w, 3))
    return noisy, clean


def build(scenario: str, seed: int = 0, noise: float | None = None) -> dict:
    fn, cause = SCENARIOS[scenario]
    rng = random.Random(f"{scenario}:{seed}")
    mag = 1 if seed == 0 else 0
    noisef = 1.0 if seed == 0 else rng.uniform(0.8, 1.6)
    noisef = noise if noise is not None else noisef
    sc = fn(rng, mag)
    tags, clean = {}, {}
    for spec, shape in sc["tags"]:
        spec = dict(spec)
        spec["series"], clean[spec["id"]] = _series(rng, spec, shape, noisef)
        tags[spec.pop("id")] = spec
    events = list(sc["events"])
    key = {t for t, *_ in events} | {sc["key_t"]}
    used = {d for s in tags.values() for d in fabric.link_devices(s["link"])}
    pool = [d for d in DISTRACTORS if d[0] not in used]
    rng.shuffle(pool)
    for eq, kind, text in pool[:2]:
        for _ in range(20):
            t = rng.randint(6, N - 8)
            if all(abs(t - k) > 10 for k in key):
                events.append((t, eq, kind, text))
                key.add(t)
                break
    evs = [{"n": n, "t": t, "time": hhmm(t), "eq": eq, "kind": kind, "text": text}
           for n, (t, eq, kind, text) in enumerate(sorted(events, key=lambda e: (e[0], e[1])), 1)]
    for e in evs:
        if e["kind"] == "maintenance_window":
            e["window"] = sc["windows"][e["eq"]]["window"]
    spec = tags[sc["alarm"]]
    at = _first_violation(spec["series"], spec)
    side = "high" if spec["hi"] is not None and spec["series"][at] > spec["hi"] else "low"
    alarm = {"tag": sc["alarm"], "t": at, "time": hhmm(at), "value": spec["series"][at],
             "text": f"{spec['desc']} {side} on {spec['link']}: {spec['series'][at]} {spec['unit']} at {hhmm(at)}"}

    decl = fabric.declared()
    obs = fabric.observed_from(decl)
    for c in decl["cables"]:
        if c["id"] in sc.get("windows", {}):
            c["custom_fields"]["maintenance"] = sc["windows"][c["id"]]
    for dev, ver in sc.get("observed_firmware", {}).items():
        obs["firmware"][dev] = ver
    for cid, (a, b) in sc.get("moves", {}).items():
        cab = next(c for c in decl["cables"] if c["id"] == cid)
        for x in obs["links"]:
            if x["a"] == cab["a"] and x["b"] == cab["b"]:
                x["a"], x["b"] = a, b
    for cid in sc.get("down", []):
        cab = next(c for c in decl["cables"] if c["id"] == cid)
        for x in obs["links"]:
            if x["a"] == cab["a"] and x["b"] == cab["b"]:
                x["oper"] = "down"
    diff = topology.reconcile(decl, obs, N - 1)
    truth_lost = impact.estimate(
        {t: {**s, "clean": clean[t]} for t, s in tags.items()}, sc["job"], N, key="clean")["lost_gpu_hours"]
    return {"id": scenario, "seed": seed, "n": N, "now": N - 1, "now_time": hhmm(N - 1), "alarm": alarm,
            "tags": tags, "events": evs, "job": sc["job"], "topology": {"declared": decl, "observed": obs, "diff": diff},
            "truth": cause, "truth_lost_gpu_hours": truth_lost,
            "truth_drift": sorted(d["id"] for d in diff if not d["expected"])}


def public(inc: dict) -> dict:
    return {k: copy.deepcopy(inc[k]) for k in ("id", "seed", "n", "now_time", "alarm", "tags", "events", "job", "topology")}


def catalog() -> list[dict]:
    return [{"id": sid, "alarm": build(sid, 0)["alarm"]["text"], "guided": sid in GUIDED} for sid in SCENARIOS]
