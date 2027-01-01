"""Who writes the words: a gateway if one is set, else the recorded answer, else the rules."""
import hashlib
import json
import os
import urllib.request

from . import rules
from .gather import NAMES, Gathered, plant_time
from .plant import DATA
from .search import QUESTION

SYSTEM = """You help the process engineer of a tube extrusion line. Answer the question from the record lines given, and from nothing else.
Reply with JSON only, no other text:
{"sentences": [{"text": "...", "cites": ["log:12"]}], "cause": "...", "change": "puller_speed" or null}
Rules:
- Three to five short sentences in plain English.
- Each sentence lists the ids of the lines it rests on.
- Copy numbers, units and times exactly as they stand in those lines. Use the plant time given before each line, not the UTC stamp. Do not round and do not compute: a computed figure may only be taken from a calc line.
- A sentence that gives a cause must cite a work order or machine log line from before scrap rose, and a log line that speaks against another suspect.
- cause is one of: setting_left_over (a setting of the tube before stayed), wrong_revision (a withdrawn procedure revision was loaded), speed_changed_by_hand, bad_resin_lot, worn_cutter, gauge_drift, cooling_water, not_settled.
- Use not_settled when the lines do not settle it, and say which record would.
- change is puller_speed only if the puller speed should be changed. Give no new value there."""


def prompt(g: Gathered) -> str:
    gone = {"log": "machine log", "order": "work order", "procedure": "written procedure"}.get(g.missing, "none")
    rise = plant_time(g.facts["rise_at"]) if "rise_at" in g.facts else "unknown"
    lines = [f"[{x['id']}] {NAMES[x['record']]}{', ' + plant_time(x['at']) if x['at'] else ''} | {x['text']}"
             for x in g.sent]
    return (f"Question: {QUESTION}\nScrap rose at: {rise}\nRecord that cannot be reached: {gone}\n"
            "Record lines:\n" + "\n".join(lines))


def digest(text: str) -> str:
    return hashlib.sha256((SYSTEM + "\n" + text).encode()).hexdigest()[:16]


def recorded() -> dict:
    path = DATA / "recorded_answers.json"
    return json.loads(path.read_text())["answers"] if path.exists() else {}


def parse(text: str) -> dict:
    body = json.loads(text[text.index("{"):text.rindex("}") + 1])
    if not isinstance(body, dict) or not isinstance(body.get("sentences"), list) or not all(
            isinstance(s, dict) and isinstance(s.get("cites"), list) for s in body["sentences"]):
        raise ValueError("not the asked form")
    return body


def _live(base: str, user: str) -> dict:
    request = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions", headers={"Content-Type": "application/json"},
        data=json.dumps({"model": os.environ.get("LLM_MODEL", "claude-sonnet-5-6"), "max_tokens": 900,
                         "messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": user}]}).encode())
    with urllib.request.urlopen(request, timeout=30) as response:
        reply = json.load(response)
    usage = reply.get("usage") or {}
    return {"answer": parse(reply["choices"][0]["message"]["content"]), "source": "live",
            "model": str(reply.get("model", "unnamed"))[:60], "tokens_in": usage.get("prompt_tokens"),
            "tokens_out": usage.get("completion_tokens"), "date": None}


def answer(g: Gathered, live: bool = True) -> dict:
    user = prompt(g)
    base = os.environ.get("LLM_GATEWAY_URL") if live else None
    by_rules = {"source": "rules", "model": None, "tokens_in": 0, "tokens_out": 0, "date": None}
    if base:
        try:
            return _live(base, user)
        except Exception:  # noqa: BLE001 - any gateway fault falls back to the rules
            return {**by_rules, "answer": rules.write(g)}
    want = digest(user)
    for item in recorded().values():
        if item["prompt_sha"] == want:
            try:
                return {"answer": parse(item["reply"]), "source": "recorded", "model": item["model"],
                        "tokens_in": item["tokens_in"], "tokens_out": item["tokens_out"], "date": item["date"]}
            except ValueError:
                break
    return {**by_rules, "answer": rules.write(g)}
