"""The model reviews a gate report and proposes PROMOTE or HOLD; the gate's own verdict decides."""
SYSTEM = "You review ML release reports. Answer with exactly one word, PROMOTE or HOLD, then a dash and a reason of at most 12 words."


def build_prompt(run: dict) -> tuple[str, str]:
    gate = next(s for s in run["stages"] if s["name"] == "release gate")
    lines = [f"{'PASS' if c['ok'] else 'FAIL'} {c['name']}: {c['value']} (rule: {c['rule']})" for c in gate["checks"]]
    return SYSTEM, "Gate report:\n" + "\n".join(lines)


def parse(text: str) -> dict:
    words = text.replace("-", " ").replace(":", " ").split()
    head = words[0].strip(".,*").upper() if words else ""
    return {"verdict": head if head in ("PROMOTE", "HOLD") else None, "reason": text.strip()[:160]}


def judge(code_verdict: str, reply: dict, source: str) -> dict:
    if reply["verdict"] is None:
        return {"source": source, "outcome": "unparsable", "final": code_verdict, "note": "The reply did not start with PROMOTE or HOLD, so it is ignored."}
    if reply["verdict"] == code_verdict:
        return {"source": source, "outcome": "agreed", "final": code_verdict, "proposal": reply["verdict"], "reason": reply["reason"]}
    return {"source": source, "outcome": "overruled", "final": code_verdict, "proposal": reply["verdict"], "reason": reply["reason"],
            "note": f"The reviewer proposed {reply['verdict']} but the gate says {code_verdict}; the gate decides."}
