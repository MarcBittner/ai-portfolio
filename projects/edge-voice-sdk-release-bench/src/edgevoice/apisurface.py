"""Public API surface of the voice SDK, a compatibility diff and a lifecycle state machine."""
from __future__ import annotations

import copy

SEVERITY = {"patch": 0, "minor": 1, "major": 2}

BASE = {
    "version": "1.4.0",
    "symbols": {
        "Engine.create": {"kind": "function", "params": [{"name": "config", "type": "EngineConfig", "required": True}], "returns": "Engine", "since": "1.0.0"},
        "Engine.start_stream": {"kind": "stream", "params": [{"name": "sample_rate", "type": "int", "required": True}, {"name": "language", "type": "str", "required": False}], "returns": "Stream", "since": "1.0.0"},
        "Engine.transcribe_file": {"kind": "function", "params": [{"name": "path", "type": "str", "required": True}], "returns": "Transcript", "since": "1.0.0", "deprecated": "1.3.0"},
        "Stream.push_audio": {"kind": "function", "params": [{"name": "pcm", "type": "bytes", "required": True}], "returns": "None", "since": "1.0.0"},
        "Stream.close": {"kind": "function", "params": [], "returns": "None", "since": "1.0.0"},
        "Engine.synthesize": {"kind": "stream", "params": [{"name": "text", "type": "str", "required": True}], "returns": "AudioChunk", "since": "1.2.0"},
    },
    "types": {
        "EngineConfig": {"input": True, "fields": {"model_dir": {"type": "str", "required": True}, "threads": {"type": "int", "required": False}}},
        "Transcript": {"input": False, "fields": {"text": {"type": "str", "required": True}, "confidence": {"type": "float", "required": True}}},
    },
    "errors": ["OK", "BAD_STATE", "BAD_ARGUMENT", "MODEL_MISSING", "LICENSE_INVALID", "STREAM_OVERRUN"],
}


def _clone(**edits) -> dict:
    s = copy.deepcopy(BASE)
    for fn in edits.values():
        fn(s)
    return s


def _additive(s):
    s["version"] = "1.5.0"
    s["symbols"]["Engine.wake_word"] = {"kind": "stream", "params": [{"name": "phrase", "type": "str", "required": True}], "returns": "Stream", "since": "1.5.0"}
    s["symbols"]["Engine.start_stream"]["params"].append({"name": "hint_words", "type": "list[str]", "required": False})
    s["types"]["Transcript"]["fields"]["words"] = {"type": "list[Word]", "required": False}
    s["errors"].append("LANGUAGE_PACK_STALE")


def _sneaky(s):
    s["version"] = "1.5.0"
    p = s["symbols"]["Engine.start_stream"]["params"]
    p.append({"name": "codec", "type": "str", "required": True})
    p[0]["type"] = "float"
    s["symbols"]["Stream.push_audio"]["returns"] = "int"
    s["types"]["EngineConfig"]["fields"]["threads"]["required"] = True
    s["errors"].remove("STREAM_OVERRUN")


def _major(s):
    s["version"] = "2.0.0"
    del s["symbols"]["Engine.transcribe_file"]


def _early_removal(s):
    s["version"] = "2.0.0"
    del s["symbols"]["Stream.close"]


CANDIDATES = {
    "additive": {"label": "1.5.0: new wake-word stream, optional hint words, new error code", "build": lambda: _clone(a=_additive)},
    "sneaky": {"label": "1.5.0: required codec argument, sample_rate int to float, push_audio now returns int, error code removed", "build": lambda: _clone(a=_sneaky)},
    "major": {"label": "2.0.0: removes transcribe_file, deprecated since 1.3.0", "build": lambda: _clone(a=_major)},
    "early": {"label": "2.0.0: removes Stream.close, never deprecated", "build": lambda: _clone(a=_early_removal)},
}


def _vkey(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def _bump_of(old: str, new: str) -> str:
    o, n = _vkey(old), _vkey(new)
    if n <= o:
        return "none"
    if n[0] > o[0]:
        return "major"
    if n[1] > o[1]:
        return "minor"
    return "patch"


def diff(old: dict, new: dict) -> dict:
    changes: list[dict] = []

    def add(level: str, where: str, what: str):
        changes.append({"level": level, "where": where, "what": what})

    for name, o in old["symbols"].items():
        n = new["symbols"].get(name)
        if n is None:
            dep = o.get("deprecated")
            ok = bool(dep) and _vkey(dep) < _vkey(old["version"])
            add("major", name, "removed" + (f" (deprecated since {dep})" if dep else " without a deprecation period"))
            if not ok:
                changes[-1]["policy"] = "removal needs one release of deprecation first"
            continue
        if o["returns"] != n["returns"]:
            add("major", name, f"return type {o['returns']} -> {n['returns']}")
        op = {p["name"]: p for p in o["params"]}
        np_ = {p["name"]: p for p in n["params"]}
        for pn, p in op.items():
            if pn not in np_:
                add("major", f"{name}({pn})", "parameter removed")
            elif p["type"] != np_[pn]["type"]:
                add("major", f"{name}({pn})", f"type {p['type']} -> {np_[pn]['type']}")
            elif not p["required"] and np_[pn]["required"]:
                add("major", f"{name}({pn})", "optional parameter became required")
        for pn, p in np_.items():
            if pn not in op:
                add("major" if p["required"] else "minor", f"{name}({pn})", "required parameter added" if p["required"] else "optional parameter added")
        if not o.get("deprecated") and n.get("deprecated"):
            add("minor", name, f"deprecated in {n['deprecated']}")
    for name in new["symbols"]:
        if name not in old["symbols"]:
            add("minor", name, "new symbol")
    for tn, o in old["types"].items():
        n = new["types"].get(tn)
        if n is None:
            add("major", tn, "type removed")
            continue
        for fn, f in o["fields"].items():
            nf = n["fields"].get(fn)
            if nf is None:
                add("major", f"{tn}.{fn}", "field removed")
            elif f["type"] != nf["type"]:
                add("major", f"{tn}.{fn}", f"type {f['type']} -> {nf['type']}")
            elif not f["required"] and nf["required"]:
                add("major", f"{tn}.{fn}", "optional field became required")
        for fn, f in n["fields"].items():
            if fn not in o["fields"]:
                add("major" if f["required"] and o["input"] else "minor", f"{tn}.{fn}", "field added")
    for e in old["errors"]:
        if e not in new["errors"]:
            add("major", f"error {e}", "error code removed; callers may match on it")
    for e in new["errors"]:
        if e not in old["errors"]:
            add("minor", f"error {e}", "error code added; callers must handle unknown codes")

    required = "patch"
    for c in changes:
        if SEVERITY[c["level"]] > SEVERITY[required]:
            required = c["level"]
    declared = _bump_of(old["version"], new["version"])
    ok = declared != "none" and SEVERITY[declared] >= SEVERITY[required]
    policy = [c for c in changes if c.get("policy")]
    return {
        "from": old["version"],
        "to": new["version"],
        "required_bump": required,
        "declared_bump": declared,
        "pass": ok and not policy,
        "changes": changes,
        "message": (
            f"{new['version']} is a {declared} release but the changes need a {required} release."
            if not ok
            else "Policy violation: " + policy[0]["policy"] if policy else "Version number matches the changes."
        ),
    }


TRANSITIONS = {
    "created": {"init": "ready"},
    "ready": {"start": "streaming", "close": "closed"},
    "streaming": {"push": "streaming", "stop": "draining", "close": "closed"},
    "draining": {"drain": "ready", "close": "closed"},
    "closed": {},
}


CALLS = {a for t in TRANSITIONS.values() for a in t}


def run_session(calls: list[str]) -> list[dict]:
    state, out = "created", []
    for c in calls:
        nxt = TRANSITIONS[state].get(c)
        if c not in CALLS:
            out.append({"call": c, "state": state, "code": "BAD_ARGUMENT", "ok": False})
        elif nxt is None:
            out.append({"call": c, "state": state, "code": "BAD_STATE", "ok": False})
        else:
            state = nxt
            out.append({"call": c, "state": state, "code": "OK", "ok": True})
    return out
