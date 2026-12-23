"""Commissioning call notes to action items. The model only picks sentences: the action is the note's own words."""
import json
import os
import re
import urllib.request

SYSTEM = ('Read the commissioning call notes. Return only a JSON array. Each element: {"quote": exact words copied from '
          'the notes, "owner": person named in the notes or "", "blocks_billing": true if the work must finish '
          "before the equipment is accepted or tested}. Include only things someone still has to do.")
TODO = re.compile(r"\b(will|needs? to|must|to do|action|follow up|send|schedule|retest|replace)\b", re.IGNORECASE)
HOLD = re.compile(r"\b(test|retest|torque|retorque|replace|energi[sz]|punch|accept|inspection|sign)", re.IGNORECASE)


def gateway(prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                         "max_tokens": 600}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "closeout-readiness-desk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def flat(s: str) -> str:
    return " ".join(s.split()).lower()


def by_rules(note: str, owner: str) -> list[dict]:
    parts = [s.strip(" -•\t") for s in re.split(r"\n|(?<=[a-z0-9]{3}[.;])\s+", note)]
    return [{"text": s.rstrip(".;")[:160], "owner": owner, "blocks_billing": bool(HOLD.search(s))}
            for s in parts if TODO.search(s)][:8]


def from_model(raw: str, note: str, owner: str) -> list[dict]:
    rows = json.loads(raw[raw.index("["):raw.rindex("]") + 1])
    out = []
    for r in rows:
        quote = str(r.get("quote", ""))
        if len(quote) > 8 and flat(quote) in flat(note):
            named = str(r.get("owner") or "")
            out.append({"text": " ".join(quote.split()).rstrip(".;")[:160],
                        "owner": named[:60] if named and flat(named) in flat(note) else owner,
                        "blocks_billing": r.get("blocks_billing") is True})
    return out[:8]


def extract(note: str, owner: str, visitor: str = "", chat=gateway) -> tuple[list[dict], str]:
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(note, visitor)
            items = from_model(text, note, owner)
            if items:
                return items, f"Read by {label.split(' - ')[0]}; each item is checked against a quote from the notes"
        except (OSError, RuntimeError, KeyError, ValueError, TypeError, AttributeError):
            pass
    return by_rules(note, owner), "Read by keyword rules (no model answer was usable)"
