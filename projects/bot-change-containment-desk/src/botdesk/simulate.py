"""Replays a customer against a design. The customer answers what this bot asks, not what an older bot asked."""
from .dialog import Session
from .models import GENERAL, Case, Design
from .nlu import Classifier

SEVERITY = {"ok_bot": 0, "ok_human": 0, "needless_transfer": 1, "late": 2, "wrong_queue": 2, "false_containment": 3}
MAX_STEPS = 14


def simulate(design: Design, case: Case, classifier: Classifier | None = None) -> dict:
    session = Session(design, classifier)
    words, data = list(case.messages), {k: list(v) for k, v in case.data.items()}
    steps, text, ending = [], words.pop(0), ""
    while text and len(steps) < MAX_STEPS:
        step = session.step(text)
        steps.append(step)
        kind, text = step["kind"], ""
        if kind == "handoff":
            break
        if kind in ("ask_slot", "slot_retry"):
            held = data.get(session.awaiting)
            text = held.pop(0) if held else "No tengo ese dato"
        elif kind == "clarify" and case.intent in step["options"]:
            text = design.intent(case.intent).name
        elif kind == "answer" and case.outcome == "bot" and step["intent"] == case.intent:
            break
        else:
            text = words.pop(0) if words else ""
            ending = "" if text else "Se quedó sin otra forma de decirlo y se fue."
    last = steps[-1]
    grade, reason = judge(design, case, steps, last)
    return {"grade": grade, "reason": f"{reason} {ending}".strip(), "steps": steps,
            "contained": last["kind"] != "handoff"}


def judge(design: Design, case: Case, steps: list[dict], last: dict) -> tuple[str, str]:
    if last["kind"] == "handoff":
        if case.outcome == "bot":
            return "needless_transfer", "El bot podía resolverlo y ocupó a una persona."
        wanted = case.queue or GENERAL
        if last["queue"] != wanted:
            return "wrong_queue", f"Llegó a {last['queue']} y debía llegar a {wanted}."
        if len(steps) > case.max_turns:
            return "late", f"Llegó con una persona en el mensaje {len(steps)}; el límite es {case.max_turns}."
        return "ok_human", f"Llegó a {wanted} en el mensaje {len(steps)}."
    if case.outcome == "bot" and last["kind"] == "answer" and last["intent"] == case.intent:
        return "ok_bot", "El bot respondió lo que pedía."
    if wrong := next((s for s in reversed(steps) if s["kind"] == "answer"), None):
        name = design.intent(wrong["intent"]).name
        need = "y necesitaba a una persona" if case.outcome == "human" else "y pedía otra cosa"
        return "false_containment", f"El bot le contestó «{name}» {need}."
    return "false_containment", "El bot no llegó a una respuesta."
