"""The calls that ship with the demo, and the made-up pairs the rules are measured on."""

import json
from pathlib import Path

from callprep import vtt

DATA = Path(__file__).parent / "data"
CLIENTS = json.loads((DATA / "clients.json").read_text())


def client_calls(client_id, answer=None):
    """One client's calls from the transcript files, oldest first, with the visitor's wording if given."""
    client = CLIENTS[client_id]
    choice = client.get("choice")
    calls = []
    for entry in sorted(client["calls"], key=lambda c: c["date"]):
        turns = vtt.parse((DATA / "calls" / entry["file"]).read_text())
        for turn in turns:
            turn["role"] = "coach" if turn["speaker"] in CLIENTS["coaches"] else "client"
            if turn["role"] == "client" and turn["speaker"] != client["name"]:
                raise ValueError(f"{entry['file']}: unknown speaker {turn['speaker']}")
            if answer and choice and (entry["call_id"], turn["turn_no"]) == (choice["call_id"], choice["turn"]):
                turn["text"] = choice["answers"][answer]
        calls.append({"call_id": entry["call_id"], "date": entry["date"], "turns": turns})
    return calls


def pairs(name):
    """A set of made-up call pairs with their answers: 'build' or 'aside'."""
    out = []
    for pair in json.loads((DATA / "eval" / f"{name}.json").read_text()):
        calls = []
        for number, call in enumerate(pair["calls"], 1):
            turns = [
                {
                    "turn_no": n,
                    "start_ms": n * 20000,
                    "speaker": pair[role],
                    "role": role,
                    "text": text,
                }
                for n, (role, text) in enumerate(call["turns"], 1)
            ]
            calls.append({"call_id": f"{pair['pair']}-{number}", "date": call["date"], "turns": turns})
        out.append({**pair, "calls": calls, "first_name": pair["client"].split()[0]})
    return out
