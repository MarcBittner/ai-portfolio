"""The tool-use loop. `model` takes (system, messages, tools) and returns a Messages API reply, so Claude and the built-in reader are swappable."""

from .tools import TOOLS, Session

SYSTEM = """You write a call note for a loan officer from a phone transcript.
Record each fact with record_fact, quoting the caller. When the caller corrects a figure, record the latest one.
Then call check_program, then submit_note. Never compute, never guess, never say whether a loan is approved.
If a tool returns an error, fix the call or leave the fact out."""
MAX_TURNS = 8


def run(transcript: str, model, fail_check_once: bool = False) -> dict:
    session = Session(transcript)
    messages = [{"role": "user", "content": transcript}]
    steps, submitted, failed = [], False, False
    for turn in range(1, MAX_TURNS + 1):
        reply = model(SYSTEM, messages, TOOLS)
        messages.append({"role": "assistant", "content": reply["content"]})
        calls = [b for b in reply["content"] if b["type"] == "tool_use"]
        if not calls:
            break
        results = []
        for call in calls:
            try:
                if call["name"] == "check_program" and fail_check_once and not failed:
                    failed = True
                    raise TimeoutError("the rules database did not answer in time")
                out, error = dispatch(session, call["name"], call["input"]), False
            except (ValueError, TypeError, TimeoutError) as e:
                out, error = str(e), True
            submitted = submitted or (call["name"] == "submit_note" and not error)
            steps.append({"turn": turn, "tool": call["name"], "input": call["input"], "result": out, "error": error})
            results.append({"type": "tool_result", "tool_use_id": call["id"], "content": out, "is_error": error})
        messages.append({"role": "user", "content": results})
        if submitted:
            break
    return {"steps": steps, "note": session.note, "facts": {k: f["value"] for k, f in session.facts.items()}, "messages": messages,
            "stopped": "submitted" if submitted else "gave up: no note was produced, a person takes the whole call"}


def dispatch(session: Session, name: str, args: dict) -> str:
    handler = {"record_fact": session.record_fact, "check_program": session.check_program, "submit_note": session.submit_note}.get(name)
    if handler is None:
        raise ValueError(f"unknown tool {name}")
    return handler(**args)
