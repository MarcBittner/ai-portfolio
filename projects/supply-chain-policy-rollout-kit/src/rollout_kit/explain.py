from __future__ import annotations

import json
import re

from rollout_kit import llm
from rollout_kit.scan import REASON

SYSTEM = ("You are a security engineer writing for a customer's developer. In two short sentences "
          "explain why this dependency was flagged, using only the facts given. Do not invent "
          "numbers, versions or links.")


def template(row: dict) -> str:
    why = [REASON.get(h, "a customer rule matched") for h in row["hits"]]
    fx = row["facts"]
    fix = [a["fixed_in"] for a in fx["advisories"] if a["fixed_in"] not in ("none", "")]
    tail = f" Upgrade to {fix[0]} or later." if fix else " Replace it or remove it from the build."
    if fx["typosquat_of"]:
        tail = f" It imitates {fx['typosquat_of']}; remove it and install the real one."
    return f"{row['name']} is {row['verdict']}ed because " + "; ".join(why) + "." + tail


def _ok(row: dict):
    allowed = set(re.findall(r"\d+(?:\.\d+)*", json.dumps(row["facts"]) + row["name"] + row["version"]))

    def check(text: str) -> bool:
        if re.search(r"https?://|www\.", text.lower()):
            return False
        return all(n in allowed for n in re.findall(r"\d+(?:\.\d+)*", text))
    return check


def explain(row: dict, visitor: str = "") -> dict:
    facts = {k: v for k, v in row["facts"].items() if v not in (None, False, "", [])}
    prompt = (f"Package: {row['name']} {row['version']} in repo {row['repo']}"
              f"{' (dev dependency)' if row['dev'] else ''}\nRules hit: "
              + ", ".join(REASON.get(h, h) for h in row["hits"]) + f"\nFacts: {json.dumps(facts)}")
    out = llm.chat(SYSTEM, prompt, template(row), visitor=visitor, max_tokens=60, check=_ok(row))
    return out
