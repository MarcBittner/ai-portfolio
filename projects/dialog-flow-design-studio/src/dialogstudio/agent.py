"""The dialog engine, the channel renderers, the compiled prompt and the handoff packet."""
import re

from .design import ACTIONS, BEHAVIOURS, COMPANY, INTENTS, JOURNEYS, PERSONAS, SLOTS, SUMMARIES, VERSIONS
from .nlu import CLASSIFIER, MARGIN, THRESHOLD

UPSET = re.compile(r"\b(ridiculous|useless|angry|furious|terrible|worst|fed up|third time|complain)\b")
PICK = {"1": 0, "2": 1, "one": 0, "two": 1, "first": 0, "second": 1}


def new_state() -> dict:
    return {"intent": None, "slots": {}, "asking": None, "reprompts": 0, "choices": [], "confirming": False, "done": False, "handoff": None, "history": [], "actions": []}


def _label(intent: str) -> str:
    return INTENTS[intent]["goal"].lower()


def _handoff(state: dict, reason: str, channel: str) -> dict:
    journey = JOURNEYS.get(state["intent"] or "human_agent")
    priority = "urgent" if state["intent"] == "power_outage" and state["slots"].get("safety") == "yes" else "normal"
    state["done"] = True
    state["handoff"] = {
        "queue": journey["queue"], "priority": priority, "channel": channel, "reason": reason, "intent": state["intent"],
        "collected": dict(state["slots"]), "still_needed": [s for s in journey["slots"] if s not in state["slots"]],
        "transcript": [f"{h['who']}: {h['text']}" for h in state["history"]],
    }
    return state["handoff"]


def step(state: dict, text: str, persona: str, version: str, channel: str) -> dict:
    """One customer turn. Returns the reply parts, buttons and NLU ranking; mutates state."""
    p, rules = PERSONAS[persona], set(VERSIONS[version]["rules"])
    said = text.strip().lower()
    state["history"].append({"who": "customer", "text": text.strip()})
    say: list[str] = []
    buttons: list[str] = []
    ranking = CLASSIFIER.rank(said)

    def out(end: str | None = None) -> dict:
        if end:
            _handoff(state, end, channel)
            say.append(f"I'm passing you to the {state['handoff']['queue']} team with what you've told me, so you won't have to repeat it.")
        state["history"].append({"who": p["name"], "text": " ".join(say)})
        return {"say": say, "buttons": buttons, "ranking": ranking[:3]}

    if state["done"]:
        say.append("This conversation is closed. Start a new one.")
        return out()
    if "escalate_frustration" in rules and UPSET.search(said):
        say.append(p["empathy"])
        return out("customer is upset")
    if ranking[0][0] == "human_agent" and ranking[0][1] >= 0.5:
        state["intent"] = state["intent"] or "human_agent"
        return out("customer asked for a person")

    if state["confirming"]:
        if re.search(r"\b(yes|yeah|confirm|correct)\b", said):
            return _act(state, say, out)
        if re.search(r"\b(no|wrong|cancel)\b", said):
            state.update(confirming=False, slots={k: v for k, v in state["slots"].items() if k == "account"})
            say.append("No problem, nothing was changed. Let's redo it.")
            return _ask(state, say, out, p, rules)
        say.append(f"{p['retry']} Please say yes or no.")
        buttons.extend(["yes", "no"])
        return out()

    if state["intent"] is None:
        choice = None
        if state["choices"]:
            choice = next((state["choices"][i] for k, i in PICK.items() if re.search(rf"\b{k}\b", said)), None)
        top, score = ranking[0]
        unsure = score < THRESHOLD or score - ranking[1][1] < MARGIN
        if choice is None and unsure and "clarify_low_confidence" in rules:
            state["reprompts"] += 1
            if state["reprompts"] > 2:
                return out("intent not understood after two tries")
            state["choices"] = [ranking[0][0], ranking[1][0]]
            say.append(f"{p['retry']} Do you want to: 1, {_label(ranking[0][0])}; or 2, {_label(ranking[1][0])}?")
            buttons.extend(["1", "2"])
            return out()
        state.update(intent=choice or top, choices=[], reprompts=0)
        if state["intent"] == "human_agent":
            return out("customer asked for a person")
        say.append(p["ack"])

    for slot in JOURNEYS[state["intent"]]["slots"]:
        if slot not in state["slots"]:
            found = re.search(SLOTS[slot]["pattern"], said)
            # A yes/no or bare number only answers the question actually asked.
            if found and (slot not in ("safety", "monthly") or state["asking"] == slot):
                state["slots"][slot] = found.group(1).upper() if slot == "postcode" else found.group(1)
                state["reprompts"] = 0
                said = said.replace(found.group(1), " ", 1)
    return _ask(state, say, out, p, rules)


def _ask(state, say, out, p, rules):
    journey = JOURNEYS[state["intent"]]
    needed = list(journey["slots"])
    if "safety_first" not in rules and "safety" in needed:
        needed.remove("safety")
    missing = next((s for s in needed if s not in state["slots"]), None)
    if missing:
        if state["asking"] == missing:
            state["reprompts"] += 1
            if state["reprompts"] >= 2 and "max_two_reprompts" in rules:
                return out(f"could not collect {missing}")
            say.append(p["retry"])
        state["asking"] = missing
        say.append(SLOTS[missing]["ask"])
        if missing == "safety":
            say_buttons = ["yes", "no"]
            result = out()
            result["buttons"].extend(say_buttons)
            return result
        return out()
    state["asking"] = None
    if journey["writes"] and "confirm_before_write" in rules:
        state["confirming"] = True
        say.append(f"Just to check: you want me to {SUMMARIES[journey['action']].format(**state['slots'])}. Is that right?")
        result = out()
        result["buttons"].extend(["yes", "no"])
        return result
    return _act(state, say, out)


def _act(state, say, out):
    journey = JOURNEYS[state["intent"]]
    say.append(ACTIONS[journey["action"]].format(**state["slots"]))
    state["actions"].append(journey["action"])
    state.update(confirming=False, done=True)
    if state["slots"].get("safety") == "yes":
        return out("powered medical equipment at an outage address")
    return out()


def render(channel: str, say: list[str], buttons: list[str]) -> dict:
    """The same turn shaped for each channel: spoken with keypad options, chat with quick replies, SMS in 160 character segments."""
    text = " ".join(say)
    if channel == "voice":
        spoken = re.sub(r"£(\d+)(?:\.(\d\d))?", lambda m: f"{m[1]} pounds" + (f" {int(m[2])}" if m[2] and int(m[2]) else ""), text)
        spoken = re.sub(r"\b\d{5,6}\b", lambda m: " ".join(m[0]), spoken)
        keys = {"yes": "press 1", "no": "press 2", "1": "press 1", "2": "press 2"}
        return {"channel": "voice", "text": spoken, "options": [f"say '{b}' or {keys[b]}" for b in buttons], "barge_in": True}
    if channel == "sms":
        tail = f" Reply {' or '.join(buttons)}." if buttons else ""
        words, segments = (text + tail).split(), [""]
        for w in words:
            if len(segments[-1]) + len(w) + 1 > 160:
                segments.append("")
            segments[-1] = f"{segments[-1]} {w}".strip()
        return {"channel": "sms", "text": "\n".join(segments), "segments": len(segments), "options": []}
    return {"channel": "chat", "text": text, "options": buttons}


def compile_prompt(persona: str, version: str) -> str:
    p = PERSONAS[persona]
    lines = [f"You are {p['name']}, the customer service assistant for {COMPANY}. {p['brief']}", "", "You can help with:"]
    lines += [f"- {name}: {spec['goal']}; collect {', '.join(JOURNEYS[name]['slots']) or 'nothing'}." for name, spec in INTENTS.items()]
    lines += ["", "Rules:"]
    lines += [f"{i}. {BEHAVIOURS[r]}" for i, r in enumerate(VERSIONS[version]["rules"], 1)] or ["(none yet)"]
    return "\n".join(lines)
