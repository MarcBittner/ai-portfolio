"""Ask a model for a wiring change, then solve it before anyone sees it."""
import json
import os
import re
import secrets
import urllib.request

from . import fixes
from .drawing import Invalid
from .physics import solve

SYSTEM = (
    "You fix DC wiring harness drawings. Propose the lightest wiring change that clears every finding. "
    "Lower AWG is thicker wire. Never change loads or the length of an existing wire, and never touch a locked wire. "
    'Answer with JSON only: {"changes": [...]} with at most 4 items, each one of: '
    '{"wire": "W3", "awg": 16}, {"wire": "W3", "fuse": 15}, {"remove": "W4"}, '
    '{"add": {"from": "FUSE PANEL", "to": "LIDAR", "awg": 16, "length": 7.5, "fuse": 7.5}}. '
    "A new wire is at least as long as the existing route between its ends."
)


class Rejected(Exception):
    pass


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": 500}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "harness-diagram-merge-check"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    with urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), headers), timeout=25) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("model") or "language model"


def brief(doc: dict, solved: dict, locked: set[str]) -> str:
    nodes = doc["nodes"]
    return json.dumps({
        "findings": [f["text"] for f in solved["findings"]],
        "locked": [doc["wires"][k]["label"] for k in locked],
        "loads": [{"name": n["label"], "watts": n["power"], "min_volts": n["min_v"]}
                  for n in nodes.values() if n["kind"] == "load"],
        "wires": [{"wire": w["label"], "from": nodes[w["a"]]["label"], "to": nodes[w["b"]]["label"], "awg": w["awg"],
                   "length": w["length"], "fuse": w["fuse"], "amps": round(abs(solved["wires"][k]["amps"]), 1),
                   "safe_amps": solved["wires"][k]["ampacity"]} for k, w in doc["wires"].items()],
        "gauges": [22, 20, 18, 16, 14, 12, 10, 8]})


def shortest_route(doc: dict, a: str, b: str) -> float:
    far, todo = {a: 0.0}, {a}
    while todo:
        k = min(todo, key=far.get)
        todo.remove(k)
        for w in doc["wires"].values():
            if k in (w["a"], w["b"]):
                other = w["b"] if w["a"] == k else w["a"]
                if far[k] + w["length"] < far.get(other, 1e9):
                    far[other] = far[k] + w["length"]
                    todo.add(other)
    return far.get(b, 0.0)


def read(text: str, doc: dict, locked: set[str]) -> list[dict]:
    """Turn the model's answer into edits, or say what is wrong with it."""
    try:
        changes = json.loads(re.search(r"\{.*\}", text, re.DOTALL).group(0))["changes"]
        if not isinstance(changes, list) or not all(isinstance(c, dict) for c in changes):
            raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError):
        raise Rejected("could not be read") from None
    if not changes:
        raise Rejected("made no change")
    if len(changes) > 4:
        raise Rejected("made more than 4 changes")
    wires = {w["label"]: k for k, w in doc["wires"].items()}
    nodes = {name: k for k, n in doc["nodes"].items() for name in (k, n["label"])}
    ops = []

    def wire(label):
        if not isinstance(label, str) or label not in wires:
            raise Rejected(f"names {str(label)[:12]}, which is not on the drawing")
        if wires[label] in locked:
            raise Rejected(f"touches {label}, which you asked to leave alone")
        return wires[label]

    for c in changes:
        if "wire" in c:
            key, fields = wire(c["wire"]), set(c) - {"wire"}
            if "length" in fields:
                raise Rejected("changes the length of an existing wire")
            if not fields or not fields <= {"awg", "fuse"}:
                raise Rejected("changes something other than gauge or fuse")
            ops += [fixes.put(key, f, c[f]) for f in sorted(fields)]
        elif "remove" in c:
            ops.append({"kind": "remove", "key": wire(c["remove"])})
        elif isinstance(c.get("add"), dict):
            w = c["add"]
            a, b = nodes.get(str(w.get("from"))), nodes.get(str(w.get("to")))
            if not a or not b:
                raise Rejected("adds a wire to a part that is not on the drawing")
            length = w.get("length")
            if isinstance(length, (int, float)) and length < shortest_route(doc, a, b) - 0.05:
                raise Rejected("adds a wire shorter than the route it follows")
            on_mast = any(e in (x["a"], x["b"]) and x["bundle"] == "mast" for x in doc["wires"].values() for e in (a, b)
                          if doc["nodes"][e]["kind"] == "load")
            ops.append({"kind": "add", "wire": {"id": f"w-{secrets.token_hex(4)}", "a": a, "b": b, "awg": w.get("awg"),
                                                "length": length, "fuse": w.get("fuse"),
                                                "bundle": "mast" if on_mast else "deck"}})
        else:
            raise Rejected("may change only wires, not loads")
    return ops


def propose(doc: dict, locked: set[str], visitor: str, chat=gateway) -> dict:
    found = fixes.search(doc, locked)
    note = "No model is connected. Code searched the wiring changes itself."
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, brief(doc, solve(doc), locked), visitor)
            ops = read(text, doc, locked)
            _, solved = fixes.attempt(doc, ops)
            if solved["findings"]:
                raise Rejected(f"still fails: {solved['findings'][0]['text']}")
            best = fixes.option(doc, ops, "model")
            rest = [o for o in found["options"] if o["title"] != best["title"]]
            return {"source": label, "note": "The model's change was solved on a copy and passes every rule.",
                    "options": [best, *rest][:fixes.SHOWN], "tested": found["tested"] + 1}
        except (Rejected, Invalid) as e:
            note = f"The model's change was thrown out. It {e}." if isinstance(e, Rejected) else \
                f"The model's change was thrown out: {e}."
        except (OSError, RuntimeError, KeyError, IndexError, TypeError, ValueError):
            note = "The model did not answer. Code searched the wiring changes itself."
    return {"source": "rules", "note": note, **found}
