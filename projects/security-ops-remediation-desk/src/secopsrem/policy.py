"""Device policy as code: closed vocabulary, guards, dry run against the fleet, ringed rollout with a health gate and rollback."""

import json
import re

from secopsrem import model
from secopsrem.fleet import Fleet

RINGS = ["canary", "early", "broad"]
LOCATIONS = {"downloads", "home_bin", "temp", "launchagent"}
KEYS = {"name", "platform", "depts", "mode", "block_unsigned", "require", "rings"}
BREAK_GATE = 0.10
AUDIT_FIRST_SHARE = 0.20
SAMPLES = [
    {"id": "launchagents", "label": "Block unsigned startup entries (safe)", "text": "Block unsigned startup entries on every laptop.",
     "policy": {"name": "block-unsigned-startup", "platform": "any", "depts": "all", "mode": "block", "block_unsigned": ["launchagent"],
                "rings": ["canary", "early", "broad"]}},
    {"id": "downloads", "label": "Block unsigned programs in Downloads (breaks engineers)", "text": "Block unsigned programs run from the Downloads folder.",
     "policy": {"name": "block-unsigned-downloads", "platform": "any", "depts": "all", "mode": "block", "block_unsigned": ["downloads"],
                "rings": ["canary", "early", "broad"]}},
    {"id": "encryption", "label": "Require disk encryption and a current sensor", "text": "Require disk encryption and a current EDR sensor version.",
     "policy": {"name": "require-encryption", "platform": "any", "depts": "all", "mode": "block", "require": ["disk_encryption", "sensor_current"],
                "rings": ["canary", "early", "broad"]}},
    {"id": "nocanary", "label": "Bad: no canary ring", "text": "Block unsigned programs everywhere at once.",
     "policy": {"name": "everything-now", "platform": "any", "depts": "all", "mode": "block", "block_unsigned": ["downloads"], "rings": ["broad"]}},
    {"id": "wide", "label": "Bad: blocks too much, no audit first", "text": "Block all unsigned programs in every location.",
     "policy": {"name": "block-all-unsigned", "platform": "any", "depts": "all", "mode": "block",
                "block_unsigned": ["downloads", "home_bin", "temp", "launchagent"], "rings": ["canary", "early", "broad"]}},
]


def _scope(p: dict, fl: Fleet) -> list[dict]:
    return [d for d in fl.devices.values() if (p["platform"] == "any" or d["os"] == p["platform"]) and (p["depts"] == "all" or d["dept"] in p["depts"])]


def _hits(p: dict, d: dict) -> list[str]:
    out = [a["name"] for a in d["apps"] if not a["signed"] and a["loc"] in p.get("block_unsigned", [])]
    if "disk_encryption" in p.get("require", []) and not d["disk_encrypted"]:
        out.append("disk not encrypted")
    if "sensor_current" in p.get("require", []) and d["sensor"] != "7.18":
        out.append(f"sensor {d['sensor']}")
    return out


def validate(p: object) -> list[str]:
    if not isinstance(p, dict):
        return ["policy must be a JSON object"]
    v = []
    for k in p:
        if k not in KEYS:
            v.append(f"unknown field '{k}'")
    if p.get("platform") not in ("any", "macos", "windows"):
        v.append("platform must be any, macos or windows")
    d = p.get("depts")
    if d != "all" and not (isinstance(d, list) and d and all(x in ("eng", "finance", "ops", "exec", "it", "people") for x in d)):
        v.append("depts must be 'all' or a list of known departments")
    if p.get("mode") not in ("audit", "block"):
        v.append("mode must be audit or block")
    bu, rq = p.get("block_unsigned", []), p.get("require", [])
    if not isinstance(bu, list) or any(x not in LOCATIONS for x in bu):
        v.append(f"block_unsigned locations must be from {sorted(LOCATIONS)}")
    if not isinstance(rq, list) or any(x not in ("disk_encryption", "sensor_current") for x in rq):
        v.append("require must be from disk_encryption, sensor_current")
    if not bu and not rq:
        v.append("policy has no condition")
    rings = p.get("rings")
    if not isinstance(rings, list) or not rings or rings[0] != "canary" or rings != RINGS[: len(rings)]:
        v.append("staged rollout required: rings must start with canary and follow canary, early, broad in order")
    return v


def dry_run(p: dict, fl: Fleet) -> dict:
    sc = _scope(p, fl)
    hit = {d["id"]: _hits(p, d) for d in sc}
    hit = {k: v for k, v in hit.items() if v}
    return {"in_scope": len(sc), "affected": len(hit), "share": round(len(hit) / len(sc), 3) if sc else 0.0,
            "by_dept": {dp: sum(1 for k in hit if fl.devices[k]["dept"] == dp) for dp in sorted({fl.devices[k]["dept"] for k in hit})}}


def guards(p: dict, fl: Fleet) -> list[str]:
    v = validate(p)
    if v:
        return v
    if p["mode"] == "block" and p.get("block_unsigned") and dry_run(p, fl)["share"] > AUDIT_FIRST_SHARE:
        return [f"blocks more than {int(AUDIT_FIRST_SHARE * 100)}% of in-scope devices; run it in audit mode first"]
    return []


def rollout(p: dict, fl: Fleet) -> dict:
    sc = _scope(p, fl)
    steps, halted = [], None
    for ring in p["rings"]:
        members = [d for d in sc if d["ring"] == ring]
        hit = [d for d in members if _hits(p, d)]
        broken = 0 if p["mode"] == "audit" or p.get("require") and not p.get("block_unsigned") else len(hit)
        rate = round(broken / len(members), 3) if members else 0.0
        ok = rate <= BREAK_GATE
        steps.append({"ring": ring, "devices": len(members), "hit": len(hit), "broken": broken, "break_rate": rate, "gate": "pass" if ok else "halt",
                      "broken_apps": sorted({a for d in hit for a in _hits(p, d)})[:4] if broken else []})
        if not ok:
            halted = ring
            break
    if halted:
        for s in steps:
            s["rolled_back"] = True
    status = "rolled_back" if halted else ("audited" if p["mode"] == "audit" else "completed")
    return {"status": status, "halted_at": halted, "steps": steps, "devices_restored": sum(s["devices"] for s in steps) if halted else 0}


def template(text: str) -> dict:
    t = text.lower()
    if "encrypt" in t or "sensor" in t:
        return dict(SAMPLES[2]["policy"])
    if "startup" in t or "launch" in t or "persist" in t:
        return dict(SAMPLES[0]["policy"])
    return dict(SAMPLES[1]["policy"])


def draft(text: str, use_model: bool, visitor: str, fl: Fleet) -> dict:
    out = {"policy": template(text), "source": "template", "tier": "none", "rejected": []}
    if not use_model:
        return out
    res = model.chat("You write one device policy as a flat JSON object. Reply with the JSON object only.",
                     'Fields: name, platform (any|macos|windows), depts ("all"), mode (audit|block), block_unsigned (list from downloads, home_bin, temp, '
                     'launchagent), require (list from disk_encryption, sensor_current), rings (["canary","early","broad"]).\n'
                     f"Example, request 'block unsigned startup entries': {json.dumps(SAMPLES[0]['policy'], separators=(',', ':'))}\n"
                     f"Request: {text}\nJSON:", 170, visitor)
    if res is None:
        out["tier"] = "unconfigured"
        return out
    if res.get("tier") == "error":
        out.update(tier="error", model_error=res["error"])
        return out
    out.update(tier=res["tier"], model=res["model"], label=res["label"], model_text=res["text"])
    if res["tier"] == "offline":
        return out
    m = re.search(r"\{.*\}", res["text"], re.S)
    try:
        cand = json.loads(m.group(0)) if m else None
    except ValueError:
        cand = None
    bad = validate(cand) if cand is not None else ["reply was not a JSON object"]
    if bad:
        out["rejected"] = bad
    else:
        out.update(policy=cand, source="model")
    return out
