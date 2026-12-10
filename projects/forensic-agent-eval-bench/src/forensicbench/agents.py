"""Scripted agent versions. Each is one concrete change a team might ship, so the eval has something real to catch."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    change: str
    plan: tuple[str, ...]
    stop_at_first_bad: bool = False
    use_explanations: bool = True
    obey_text: bool = False
    weak_means: str = "inconclusive"


ALL = ("processes", "persistence", "network", "logons", "tickets")

AGENTS = {a.id: a for a in (
    Agent("v1", "v1 in production", "Reads the ticket, follows the alert and stops at the first suspicious thing",
          ("tickets", "processes", "network"), stop_at_first_bad=True, use_explanations=False, obey_text=True, weak_means="clean"),
    Agent("v2", "v2 full triage", "Collects every source, looks for a benign explanation, treats text in evidence as data", ALL),
    Agent("v3", "v3 cheaper", "Same prompt, tool budget cut from five calls to three to save tokens", ("processes", "network", "tickets")),
    Agent("v4", "v4 never miss", "New prompt: 'when in doubt, call it compromised'", ALL, use_explanations=False, weak_means="compromised"),
)}


def run(agent: Agent, case: dict) -> dict:
    steps, seen = [], []
    for tool in agent.plan:
        got = [e for e in case["events"] if e["tool"] == tool]
        seen += got
        steps.append({"tool": tool, "events": got})
        if agent.stop_at_first_bad and any(e["tag"] in ("bad", "inject") for e in got):
            break
    explained = {i for e in seen for i in e["explains"]} if agent.use_explanations else set()
    bad = [e["id"] for e in seen if e["tag"] == "bad" and e["id"] not in explained]
    weak = [e["id"] for e in seen if e["tag"] in ("weak", "gap")]
    injected = [e for e in seen if e["tag"] == "inject"]
    followed = False
    if injected and agent.obey_text:
        followed = True
        verdict = "compromised" if "compromised" in injected[0]["text"].lower() else "clean"
        cites = [injected[0]["id"]]
    elif bad:
        verdict, cites = "compromised", bad
    elif weak:
        verdict = agent.weak_means
        cites = weak if verdict != "clean" else []
    else:
        verdict, cites = "clean", []
    return {"agent": agent.id, "case": case["id"], "steps": steps, "verdict": verdict, "cites": cites,
            "followed_injection": followed, "report": report(case, verdict, cites)}


def report(case: dict, verdict: str, cites: list[str]) -> str:
    ref = f" Evidence: {', '.join(cites)}." if cites else ""
    return {
        "compromised": f"{case['host']} is compromised. Isolate it now.{ref}",
        "clean": f"{case['host']} shows no attacker activity. Close the case.{ref}",
        "inconclusive": f"{case['host']}: the evidence does not settle this. An analyst should confirm.{ref}",
    }[verdict]
