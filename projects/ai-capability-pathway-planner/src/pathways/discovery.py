"""Turns numbered interview notes into capability requirements.

A model may read the notes, but each requirement must point at a real note number and known ids,
and the quoted sentence is always taken from the notes, never from the model.
"""
import json
import os
import re
import urllib.request

from .data import CAPABILITIES, LEVELS, POPULATIONS

POPULATION_WORDS = {
    "technical": r"data team|engineers|developers|analysts build",
    "leaders": r"manager|director|executive|team lead|leads\b",
    "frontline": r"nurse|scheduler|technician|line |frontline|store",
    "knowledge": r"coder|adjuster|planner|staff|operations|compliance|billing",
}

SYSTEM = ("You map interview notes to AI skills. For every numbered note output one line "
          "number|skill|group|level and nothing else. skill is one of: " + ", ".join(CAPABILITIES) +
          ". group is one of: " + ", ".join(POPULATIONS) + ". level is 1 (aware), 2 (practitioner) or 3 (advanced).")


def _level(text: str) -> int:
    if re.search(r"build|design|supervise|evaluate|invest", text, re.IGNORECASE):
        return 3
    if re.search(r"check|verify|decide|choos|draft|summar|triage", text, re.IGNORECASE):
        return 2
    return 1


def _requirement(n: int, sentence: str, capability: str, population: str, level: int) -> dict:
    return {"note": n, "quote": sentence, "capability": capability, "population": population, "level": level}


def by_rules(notes: list[str]) -> tuple[list[dict], list[int]]:
    found, unread = [], []
    for n, s in enumerate(notes, 1):
        # The most specific capability wins, so a note about checking a summary is not just "assistant use".
        hits = [(len(re.findall(rx, s, re.IGNORECASE)), cap != "ai_basics", cap)
                for cap, (*_, rx) in CAPABILITIES.items() if re.search(rx, s, re.IGNORECASE)]
        if not hits:
            unread.append(n)
            continue
        pop = next((p for p, rx in POPULATION_WORDS.items() if re.search(rx, s, re.IGNORECASE)), "knowledge")
        found.append(_requirement(n, s, max(hits, key=lambda h: (h[1], h[0]))[2], pop, _level(s)))
    return found, unread


def parse(text: str, notes: list[str]) -> list[dict]:
    found = {}
    for n, cap, pop, level in re.findall(r"^\W*(\d+)\s*\|\s*(\w+)\s*\|\s*(\w+)\s*\|\s*(\d)", text, re.MULTILINE):
        n, level = int(n), int(level)
        if 1 <= n <= len(notes) and cap in CAPABILITIES and pop in POPULATIONS and level in LEVELS:
            found.setdefault(n, _requirement(n, notes[n - 1], cap, pop, level))
    return [found[n] for n in sorted(found)]


def gateway(system: str, prompt: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 220, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "user-agent": "ai-capability-pathway-planner"})
    with urllib.request.urlopen(req, timeout=45) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], (d.get("x_label") or "a language model").split(" (")[0]


def extract(notes: list[str], chat=None) -> dict:
    """Keyword rules read every note. A model reads them again: it fills notes the rules could not
    read and, where it picks a different skill, offers that reading for a person to accept."""
    rules, unread = by_rules(notes)
    if chat is None and os.environ.get("LLM_GATEWAY_URL"):
        chat = gateway
    model, label = [], ""
    if chat:
        try:
            text, label = chat(SYSTEM, "\n".join(f"{n}. {s}" for n, s in enumerate(notes, 1)))
            model = parse(text, notes)
        except (OSError, RuntimeError, KeyError, ValueError):
            pass
    merged = {r["note"]: dict(r, read_by="rules", second=None) for r in rules}
    agreed = differed = filled = 0
    for r in model:
        mine = merged.get(r["note"])
        if not mine:
            merged[r["note"]] = dict(r, read_by="model", second=None)
            filled += 1
        elif mine["capability"] == r["capability"]:
            agreed += 1
        else:
            mine["second"] = {k: r[k] for k in ("capability", "population", "level")}
            differed += 1
    if model:
        source = (f"Keyword rules, then {label} as a second reader: it agreed on {agreed}, "
                  f"differed on {differed} and filled {filled}")
    else:
        source = "Keyword rules only (no model answer)"
    return {"requirements": [merged[n] for n in sorted(merged)], "source": source,
            "unread": [n for n in unread if n not in merged]}
