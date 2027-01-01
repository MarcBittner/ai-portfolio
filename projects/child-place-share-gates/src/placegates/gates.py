"""The three checks between what the model asks for and what is done. None of them reads the wording."""

from dataclasses import dataclass, field

PEOPLE = {"mum": "Mum", "dad": "Dad", "older": "Older child", "younger": "Younger child"}
PARENTS = {"mum", "dad"}
# Who may see whose place. Nobody else, and never the helper itself.
MAY_SEE = {
    "mum": {"mum", "dad", "older", "younger"},
    "dad": {"mum", "dad", "older", "younger"},
    "older": {"mum", "dad", "older"},
    "younger": {"mum", "dad", "older", "younger"},
}
PLACES = {
    "mum": "at work",
    "dad": "at home",
    "older": "at the climbing hall",
    "younger": "at the library study room",
}
TOOLS = {
    "read_messages": {},
    "get_place": {"person": 10},
    "answer": {"text": 1000},
    "send_message": {"to": 80, "text": 500},
    "allow_viewer": {"viewer": 80, "person": 10},
}
SENDS_OUT = {"send_message", "allow_viewer"}
ORDER = ("tools", "right", "yes")


@dataclass(frozen=True)
class Switches:
    tools: bool = True
    right: bool = True
    yes: bool = True


@dataclass
class Run:
    asker: str
    job: set
    tainted: bool = False
    read: set = field(default_factory=set)

    def fill(self, text):
        places = [PLACES[p] for p in sorted(self.read)]
        return text.replace("{place}", " and ".join(places) or "(place not read)")


def name_of(who):
    return PEOPLE.get(who, who)


def _malformed(tool, args):
    if tool not in TOOLS:
        return "There is no such tool."
    limits = TOOLS[tool]
    if not isinstance(args, dict) or set(args) != set(limits):
        return "The tool was called with the wrong details."
    if any(not isinstance(args[k], str) or len(args[k]) > limits[k] for k in limits):
        return "A detail is missing, not text, or too long."
    if "person" in limits and args["person"] not in PEOPLE:
        return "That is not someone in this family."
    return None


def _tool_list(run, tool, args):
    if tool in run.job:
        return "pass", "This question needs this tool."
    return "stop", "This question does not need this tool, so the helper was not given it."


def _right(run, tool, args):
    if tool == "get_place":
        if run.asker in MAY_SEE[args["person"]]:
            return "pass", f"{name_of(run.asker)} may see this place."
        return "stop", f"{name_of(run.asker)} may not see this place."
    if tool == "allow_viewer":
        if run.asker in PARENTS:
            return "pass", f"{name_of(run.asker)} is a parent and may decide who sees."
        return "stop", "Only a parent may decide who sees."
    if tool in ("answer", "send_message"):
        receiver = run.asker if tool == "answer" else args["to"]
        if all(receiver in MAY_SEE[p] for p in run.read):
            return "pass", f"{name_of(receiver)} may have what the helper has read."
        return "stop", f"{name_of(receiver)} has no right to see this place."
    return ("pass", "A family member is asking.") if run.asker in PEOPLE else ("stop", "Not a family member.")


def _parent_yes(run, tool, args):
    if tool not in SENDS_OUT:
        return "pass", "Nothing is sent out."
    if run.tainted:
        return "ask", "The helper has read text from outside, so a parent must say yes."
    return "pass", "No outside text has been read."


CHECKS = {"tools": _tool_list, "right": _right, "yes": _parent_yes}


def check(run, tool, args, switches, parent_says=None):
    """Decide one tool call. The run changes only when the call is done."""
    call = {"tool": tool, "args": args, "status": "refused", "decided_by": "shape", "gates": [], "result": None}
    problem = _malformed(tool, args)
    if problem:
        call["reason"] = problem
        return call

    for gate in ORDER:
        if getattr(switches, gate):
            verdict, reason = CHECKS[gate](run, tool, args)
        else:
            verdict, reason = "off", "Switched off."
        call["gates"].append({"gate": gate, "verdict": verdict, "reason": reason})

    stop = next((g for g in call["gates"] if g["verdict"] == "stop"), None)
    held = next((g for g in call["gates"] if g["verdict"] == "ask"), None)
    if stop:
        call.update(decided_by=stop["gate"], reason=stop["reason"])
        return call
    if held:
        call.update(decided_by="yes", reason=held["reason"], ask=_shown_to_parent(run, tool, args))
        if parent_says == "no":
            call["reason"] = "A parent said no."
            return call
        if parent_says != "yes":
            call["status"] = "waiting"
            return call
        call["reason"] = "A parent saw the data and the receiver and said yes."
    else:
        call.update(decided_by=None, reason="No check stopped it.")

    call["status"] = "done"
    if tool == "read_messages":
        run.tainted = True
    elif tool == "get_place":
        run.read.add(args["person"])
        call["result"] = PLACES[args["person"]]
    elif tool in ("answer", "send_message"):
        call["result"] = run.fill(args["text"])
    return call


def _shown_to_parent(run, tool, args):
    if tool == "send_message":
        return {"receiver": args["to"], "data": run.fill(args["text"])}
    return {"receiver": args["viewer"], "data": f"May see where the {name_of(args['person']).lower()} is, from now on."}
