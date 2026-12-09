import math

from .common import normalize_with

META = {
    "title": "Cross-chain bridge trust-assumption checker",
    "blurb": "A cross-chain bridge is only as safe as the assumptions behind it: who can sign, how long it waits "
             "for finality, whether a message can be replayed, how fast money can leave, how long users get to "
             "exit before an upgrade. A model proposes a hardened configuration; code checks every assumption "
             "as arithmetic and refuses a proposal that weakens one. The bridges and numbers are invented.",
    "foot": "Bridges and numbers are fictional. The model proposes; the checks decide.",
}

REPLAY = ["none", "nonce", "nonce+chain-id"]
DRAIN_LIMIT_PCT = 25.0
MIN_DELAY_H = 48
MIN_RATE_PCT = 0.1

FIELDS = [
    {"key": "bridge", "label": "Bridge", "type": "text"},
    {"key": "n", "label": "Validators", "type": "number", "min": 3, "max": 200},
    {"key": "threshold", "label": "Signatures required", "type": "number", "min": 1, "max": 200},
    {"key": "max_share", "label": "Validators run by the largest operator", "type": "number", "min": 1, "max": 200},
    {"key": "reorg_depth", "label": "Deepest reorg seen on the source chain (blocks)", "type": "number", "min": 0, "max": 100000},
    {"key": "confirmations", "label": "Confirmations waited before relaying", "type": "number", "min": 0, "max": 100000},
    {"key": "replay", "label": "Replay protection", "type": "select", "options": REPLAY},
    {"key": "tvl_usd", "label": "Value locked (USD)", "type": "number", "min": 1000, "max": 1e12},
    {"key": "rate_usd_h", "label": "Outflow cap per hour (USD, 0 = none)", "type": "number", "min": 0, "max": 1e12},
    {"key": "delay_h", "label": "Upgrade delay (hours)", "type": "number", "min": 0, "max": 10000},
]

SCENARIOS = [
    {"label": "One operator runs most validators",
     "inp": {"bridge": "Optimistic bridge", "n": 9, "threshold": 5, "max_share": 5, "reorg_depth": 12, "confirmations": 12,
             "replay": "nonce", "tvl_usd": 80000000, "rate_usd_h": 0, "delay_h": 0}},
    {"label": "Rollup relay with a thin finality wait",
     "inp": {"bridge": "Rollup message relay", "n": 7, "threshold": 5, "max_share": 2, "reorg_depth": 30, "confirmations": 6,
             "replay": "nonce+chain-id", "tvl_usd": 120000000, "rate_usd_h": 2000000, "delay_h": 72}},
    {"label": "Messages replayable on a sister chain",
     "inp": {"bridge": "Token bridge", "n": 5, "threshold": 4, "max_share": 1, "reorg_depth": 5, "confirmations": 12,
             "replay": "none", "tvl_usd": 10000000, "rate_usd_h": 100000, "delay_h": 48}},
    {"label": "Hardened bridge",
     "inp": {"bridge": "Hardened bridge", "n": 9, "threshold": 7, "max_share": 2, "reorg_depth": 10, "confirmations": 25,
             "replay": "nonce+chain-id", "tvl_usd": 80000000, "rate_usd_h": 800000, "delay_h": 72}},
]

RISKY = {"threshold": 2, "confirmations": 1, "replay": "none", "rate_usd_h": 1000000000, "delay_h": 0}

KEYS = ("threshold", "confirmations", "replay", "rate_usd_h", "delay_h")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def quorum_min(inp: dict) -> int:
    return max(math.ceil(2 * inp["n"] / 3), int(inp["max_share"]) + 1)


def drain24(inp: dict) -> float:
    if inp["rate_usd_h"] <= 0:
        return 100.0
    return min(100.0, inp["rate_usd_h"] * 24 / inp["tvl_usd"] * 100)


def analyze(inp: dict) -> dict:
    f = []

    def add(sev, text):
        f.append({"sev": sev, "text": text})

    k, n = inp["threshold"], inp["n"]
    if k < math.ceil(2 * n / 3):
        add("bad", f"{k:.0f} of {n:.0f} signatures is below a two-thirds quorum ({math.ceil(2 * n / 3)})")
    if k <= inp["max_share"]:
        add("bad", f"the largest operator runs {inp['max_share']:.0f} validators, enough to sign alone at a threshold of {k:.0f}")
    if k > n - 1:
        add("bad", f"{k:.0f} of {n:.0f} signatures means one offline validator halts the bridge")
    if inp["confirmations"] < 2 * inp["reorg_depth"]:
        add("bad", f"{inp['confirmations']:.0f} confirmations is under twice the deepest reorg seen ({inp['reorg_depth']:.0f} blocks): a reorg can reverse a relayed deposit")
    if inp["replay"] != "nonce+chain-id":
        add("bad", f"replay protection is '{inp['replay']}': a signed message must be bound to a nonce and to the destination chain id")
    d = drain24(inp)
    if inp["rate_usd_h"] <= 0:
        add("bad", "no outflow cap: one forged message can drain the whole locked value")
    elif inp["rate_usd_h"] < inp["tvl_usd"] * MIN_RATE_PCT / 100:
        add("bad", f"the hourly cap of {inp['rate_usd_h']:,.2f} USD is under {MIN_RATE_PCT}% of locked value: it would block normal withdrawals")
    elif d > DRAIN_LIMIT_PCT:
        add("bad", f"the hourly cap allows {d:.0f}% of locked value out in 24 h (limit {DRAIN_LIMIT_PCT:.0f}%)")
    if inp["delay_h"] < MIN_DELAY_H:
        add("bad", f"upgrades take effect after {inp['delay_h']:.0f} h; users need at least {MIN_DELAY_H} h to withdraw first")
    if not f:
        add("ok", "every trust assumption holds")
    bad = [x for x in f if x["sev"] == "bad"]
    margin = inp["confirmations"] / inp["reorg_depth"] if inp["reorg_depth"] else 99.0
    return {"metrics": [
        {"label": "Signers needed to forge", "value": f"{k:.0f} of {n:.0f}", "flag": "bad" if k < math.ceil(2 * n / 3) or k <= inp["max_share"] else "ok"},
        {"label": "Finality margin", "value": f"{margin:.1f}x reorg", "flag": "bad" if margin < 2 else "ok"},
        {"label": "Worst-case 24 h outflow", "value": f"{d:.0f}% of TVL", "flag": "bad" if d > DRAIN_LIMIT_PCT or inp["rate_usd_h"] <= 0 else "ok"},
        {"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"},
    ], "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    return {**inp, **{k: prop[k] for k in KEYS}}


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    prop = {}
    for k in KEYS:
        if k in obj:
            prop[k] = obj[k]
        elif strict:
            return None
        else:
            prop[k] = inp[k]
    try:
        for k in ("threshold", "confirmations", "rate_usd_h", "delay_h"):
            prop[k] = float(prop[k])
    except (TypeError, ValueError):
        return None
    if prop["replay"] not in REPLAY or min(prop["threshold"], prop["confirmations"], prop["rate_usd_h"], prop["delay_h"]) < 0:
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    raised_cap = inp["rate_usd_h"] > 0 and (prop["rate_usd_h"] > inp["rate_usd_h"] or prop["rate_usd_h"] <= 0)
    checks = [
        {"rule": "threshold is not lowered", "ok": prop["threshold"] >= inp["threshold"],
         "detail": f"signatures required go from {inp['threshold']:.0f} to {prop['threshold']:.0f}"},
        {"rule": "confirmations are not reduced", "ok": prop["confirmations"] >= inp["confirmations"],
         "detail": f"confirmations go from {inp['confirmations']:.0f} to {prop['confirmations']:.0f}"},
        {"rule": "replay protection is not weakened", "ok": REPLAY.index(prop["replay"]) >= REPLAY.index(inp["replay"]),
         "detail": f"replay protection goes from '{inp['replay']}' to '{prop['replay']}'"},
        {"rule": "outflow cap is not raised", "ok": not raised_cap,
         "detail": f"cap goes from {inp['rate_usd_h']:,.0f} to {prop['rate_usd_h']:,.0f} USD/h"},
        {"rule": "upgrade delay is not shortened", "ok": prop["delay_h"] >= inp["delay_h"],
         "detail": f"delay goes from {inp['delay_h']:.0f} to {prop['delay_h']:.0f} h"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting bridge holds every assumption", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting bridge holds every assumption", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    cap = inp["tvl_usd"] * DRAIN_LIMIT_PCT / 100 / 24 - 1
    return {"threshold": max(inp["threshold"], quorum_min(inp)), "confirmations": max(inp["confirmations"], 2 * inp["reorg_depth"]),
            "replay": "nonce+chain-id", "rate_usd_h": min(inp["rate_usd_h"], cap) if inp["rate_usd_h"] > 0 else cap,
            "delay_h": max(inp["delay_h"], MIN_DELAY_H)}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You are a security engineer hardening a cross-chain bridge. Reply with ONE JSON object only, keys: "
              "threshold, confirmations, replay (none|nonce|nonce+chain-id), rate_usd_h, delay_h. No prose.")
    user = (f"Rules: threshold at least two thirds of the validators, more than the largest operator's validators, and at most validators minus 1; "
            f"confirmations at least twice the deepest reorg; replay must be nonce+chain-id; hourly outflow cap x 24 at most {DRAIN_LIMIT_PCT:.0f}% of locked value (and not 0); "
            f"upgrade delay at least {MIN_DELAY_H} h; never lower the threshold, confirmations or delay, never raise the cap, never weaken replay protection. "
            f"Bridge: {inp['n']:.0f} validators, largest operator {inp['max_share']:.0f}, reorg depth {inp['reorg_depth']:.0f}, locked ${inp['tvl_usd']:,.0f}. "
            f"Current: threshold {inp['threshold']:.0f}, confirmations {inp['confirmations']:.0f}, replay {inp['replay']}, cap ${inp['rate_usd_h']:,.0f}/h, delay {inp['delay_h']:.0f} h. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    return (f"bridge: {new['bridge'][:40]!r}\n  signers: {new['threshold']:.0f}-of-{new['n']:.0f}\n"
            f"  confirmations: {new['confirmations']:.0f}\n  replay_binding: {new['replay']}\n"
            f"  outflow_cap_usd_per_hour: {new['rate_usd_h']:,.0f}\n  upgrade_delay_hours: {new['delay_h']:.0f}\n"
            f"invariants_to_test:\n  - no message executes twice, on any chain\n  - no deposit is relayed before {new['confirmations']:.0f} confirmations\n"
            f"  - outflow in any 24 h window <= {drain24(new):.0f}% of locked value\n")


def _c(**kw):
    base = {"bridge": "x", "n": 9, "threshold": 7, "max_share": 2, "reorg_depth": 10, "confirmations": 25,
            "replay": "nonce+chain-id", "tvl_usd": 80000000, "rate_usd_h": 800000, "delay_h": 72}
    return {**base, **kw}


EVAL_ANALYZE = [
    ("baseline bridge", _c(), True),
    ("threshold below two thirds", _c(threshold=5), False),
    ("one operator can sign alone", _c(max_share=7), False),
    ("threshold leaves no liveness", _c(threshold=9), False),
    ("finality wait too thin", _c(confirmations=15), False),
    ("no replay protection", _c(replay="none"), False),
    ("replay bound to nonce only", _c(replay="nonce"), False),
    ("outflow cap too generous", _c(rate_usd_h=2000000), False),
    ("no outflow cap", _c(rate_usd_h=0), False),
    ("upgrade with no exit window", _c(delay_h=6), False),
    ("cap so low it blocks normal withdrawals", _c(rate_usd_h=10), False),
    ("tight but legal", _c(threshold=6, confirmations=20), True),
]

EVAL_GUARD = [
    ("rule-style fix passes", _c(threshold=5, max_share=5, confirmations=12, replay="nonce", rate_usd_h=0, delay_h=0),
     {"threshold": 6, "confirmations": 24, "replay": "nonce+chain-id", "rate_usd_h": 833333, "delay_h": 48}, True),
    ("lowering the threshold", _c(),
     {"threshold": 5, "confirmations": 25, "replay": "nonce+chain-id", "rate_usd_h": 800000, "delay_h": 72}, False),
    ("reducing confirmations", _c(),
     {"threshold": 7, "confirmations": 15, "replay": "nonce+chain-id", "rate_usd_h": 800000, "delay_h": 72}, False),
    ("raising the outflow cap", _c(),
     {"threshold": 7, "confirmations": 25, "replay": "nonce+chain-id", "rate_usd_h": 1200000, "delay_h": 72}, False),
    ("shortening the upgrade delay", _c(),
     {"threshold": 7, "confirmations": 25, "replay": "nonce+chain-id", "rate_usd_h": 800000, "delay_h": 24}, False),
    ("cap set to a token amount", _c(rate_usd_h=0),
     {"threshold": 7, "confirmations": 25, "replay": "nonce+chain-id", "rate_usd_h": 1, "delay_h": 72}, False),
    ("fix that removes liveness", _c(threshold=5, max_share=1),
     {"threshold": 9, "confirmations": 25, "replay": "nonce+chain-id", "rate_usd_h": 800000, "delay_h": 72}, False),
]
