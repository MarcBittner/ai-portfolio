"""Has a Claude model read every call once, in batches, and stores what it answered, with the prompts.

The model sees the calls only: no rule, no right step. Run: python tools/read_calls.py shown|a|b
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

from make_data import HERE, ROOT, build_set
from make_shown import build as build_shown
from nextstep.calls import KINDS, call_key

PROMPT = """You read transcripts of sales calls. For each call, list the statements that say one of these things.
kind is one of:
- handover: the speaker says another person now handles this decision. Put that person's name in "name".
- self_decides: the speaker says that they themselves make the decision.
- claims_other_decides: the speaker says that the person they are talking to makes the decision.
- hedge_moving: the speaker might change role, nothing decided.
- no_mail: the speaker asks for no more e-mail. mail_again: the speaker allows e-mail again.
- question: a question about the product. "answered": true only if it is answered in the same call.
- wait_until: the speaker asks to be contacted only after a day. "date": that day as YYYY-MM-DD, the next such day
  after the day of the call.
- lost: it is over, they chose something else or will not buy. hedge_lost: they might not buy, nothing decided.
- group_buys: the parent company or head office does the buying. plant_buys: this site buys it itself.
- wants_written: the speaker asks to be written to by e-mail rather than phoned.
For each statement give: kind, speaker (the speakerId), quote (the exact sentence, copied character by character),
certain (false if it is hedged or only possible). Small talk is no statement.
Answer with JSON only, no prose: {"<call number>": [statement, ...], ...}. Give every call number, [] if none.

"""
BATCH = 40


def calls_of(which: str) -> list[tuple[str, dict, list]]:
    data = build_shown() if which == "shown" else build_set(which)[0]
    transcripts = {t["callId"]: t["transcript"] for t in data["gong"]["callTranscripts"]}
    return [(call_key(c, transcripts[c["metaData"]["id"]]), c, transcripts[c["metaData"]["id"]])
            for c in data["gong"]["calls"]]


def render(batch) -> str:
    parts = []
    for number, (_, call, transcript) in enumerate(batch):
        parts.append(f"Call {number}, on {call['metaData']['started'][:10]}. Speakers: " + ", ".join(
            f"{p['speakerId']} = {p['name']}" for p in call["parties"]))
        parts += [f"  {m['speakerId']}: {s['text']}" for m in transcript for s in m["sentences"]]
    return PROMPT + "\n".join(parts) + "\n"


def ask(prompt: str) -> dict:
    with tempfile.TemporaryDirectory() as empty:
        out = subprocess.run(
            ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""],
            input=prompt, capture_output=True, text=True, timeout=290, check=True, cwd=empty).stdout
    return json.loads(out[out.index("{"): out.rindex("}") + 1])


def main(which: str) -> None:
    calls = calls_of(which)
    batches = [calls[i:i + BATCH] for i in range(0, len(calls), BATCH)]
    prompts = [render(b) for b in batches]
    with ThreadPoolExecutor(2) as pool:
        answers = list(pool.map(ask, prompts))
    target = ROOT / "src/nextstep/data" if which == "shown" else HERE / "readings" / which
    target.mkdir(parents=True, exist_ok=True)
    readings, missing = {}, 0
    for batch, answer in zip(batches, answers):
        for number, (key, _, _) in enumerate(batch):
            if str(number) not in answer:
                missing += 1
            readings[key] = [s for s in answer.get(str(number), []) if s.get("kind") in KINDS]
    (target / "call_readings.json").write_text(json.dumps(readings, indent=1) + "\n")
    saved = HERE / "recorded"
    saved.mkdir(exist_ok=True)
    for i, (prompt, answer) in enumerate(zip(prompts, answers)):
        (saved / f"calls_{which}_{i}.txt").write_text(prompt)
        (saved / f"calls_{which}_{i}.answer.json").write_text(json.dumps(answer) + "\n")
    print(which, len(calls), "calls,", len(batches), "batches,", missing, "missing")


if __name__ == "__main__":
    main(sys.argv[1])
