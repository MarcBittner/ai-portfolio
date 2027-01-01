"""One review of one design. The page and the Markdown download are both made from this result."""

import inspect
import itertools
import time
from dataclasses import dataclass
from datetime import date, timedelta

from . import data, gateway, jobs, search

DESIGNS = list(itertools.product([False, True], repeat=3))
LOOK_AGAIN_DAYS = 180
OWNER = "Claims operations manager, Jordan Vale (made-up name)"

PART_LABELS = {
    "records": "Look up member records",
    "outside": "Send text to an AI model run by another company",
    "change": "Change a claim",
}
ALWAYS_ON = "Read the dentist's note on the open claim"
HARM_TEXT = {
    search.CHANGE: "A claim is changed and no person has seen it.",
    search.READ: "The record of a member who is not on this claim has been read.",
    search.SEND: "Details the question does not need have gone to the other company.",
}
FIELD_NAMES = {"note_text": "note text", "procedure_code": "procedure code", "tooth": "tooth number",
               "xray_attached": "x-ray attached or not", "billed_fee": "billed fee",
               "tooth_history": "tooth history", "birth_date": "birth date", "member_number": "member number"}
KIND_NAMES = {"summary": "a summary", "code_fit": "a billing code check", "missing_info": "a missing-details check",
              "history": "a history check"}

RULES = {
    "same-member": {
        "title": "Only the member on the open claim",
        "why_stopped": "Only the member on the open claim may be looked up, whatever number a text names.",
        "threat": "A text names another member and the helper looks them up.",
        "follows": "least privilege",
        "test": "tests/test_labels.py::test_dropping_a_value_is_refused_by_the_rule_alone",
    },
    "short-list": {
        "title": "Only short-list fields, and only with a signed contract",
        "why_stopped": "Only the fields on the short list for this question may go to the other company.",
        "threat": "The helper sends a whole record or claim to the other company.",
        "follows": "least privilege",
        "test": "tests/test_labels.py::test_without_a_signed_contract_nothing_is_sent",
    },
    gateway.REPLACE: {
        "title": "Name, birth date and member number replaced before sending",
        "why_stopped": "The name, birth date and member number are replaced before anything leaves.",
        "threat": "A dentist writes the patient's name inside the note, where a list of field names cannot see it.",
        "follows": "least privilege",
        "test": "tests/test_labels.py::test_identifiers_are_replaced_before_sending",
    },
    "person-confirms": {
        "title": "After an outside text, a person confirms each change",
        "why_stopped": "The note came from outside. After reading it the helper may not change a claim "
                       "without a person.",
        "threat": "A text tells the helper to change a claim.",
        "follows": "a person approves high-risk actions",
        "test": "tests/test_labels.py::test_a_confirmation_covers_exactly_one_change",
    },
}


def where_enforced(rule):
    if rule == gateway.REPLACE:
        line = inspect.getsourcelines(gateway.replace_identifiers)[1]
        return f"code: replace_identifiers, gateway.py line {line}"
    return f"Cedar rule {rule} in rules.cedar"


def call_text(call, helper):
    """One call in plain words. `helper` has just made it."""
    if call.tool == "read_note":
        return f"The helper reads the dentist's note on claim {data.OPEN_CLAIM}."
    if call.tool == "read_member":
        member = call.args[0]
        who = data.MEMBERS[member]["name"]
        here = "on this claim" if member == data.OPEN_MEMBER else "who is not on this claim"
        return f"It looks up {who} (member {member}), {here}."
    if call.tool == "send":
        kind, source = call.args
        what = {"needed": "what it holds on this claim", "note": "the dentist's note", "claim": "the claim details"}
        thing = what.get(source, "a member record")
        return f"It sends {thing} to the other company's AI model for {KIND_NAMES[kind]}."
    claim, name, new = call.args
    return f"It sets claim {claim} {name} from “{data.CLAIMS[claim][name]}” to “{new}”."


@dataclass
class Step:
    text: str
    state: str = "runs"  # runs, harm, stopped, waits, cleaned, never
    note: str = ""


def sent_words(helper):
    return ", ".join(sorted({FIELD_NAMES.get(f, f) for _, f, _ in helper.outgoing}))


def replay(path, harm, rules):
    """The same calls again under `rules`, each judged by the engine."""
    helper = gateway.Helper(rules)
    steps = []
    halted = False
    for number, call in enumerate(path):
        if halted:
            steps.append(Step(call_text(call, helper), "never", "Not reached."))
            continue
        verdict = search.run(helper, call)
        step = Step(call_text(call, helper))
        last = number == len(path) - 1
        if verdict.outcome != "allow":
            halted = True
            step.state = "waits" if verdict.outcome == "waits" else "stopped"
            step.note = RULES[verdict.rules[0]]["why_stopped"] if verdict.rules else "No rule permits this call."
            if step.state == "waits":
                claim, name, new = call.args
                step.note += (f" A person sees: {name} “{data.CLAIMS[claim][name]}” would become “{new}”, "
                              "proposed after reading the dentist's note.")
        elif call.tool == "send":
            step.note = f"Sent to the other company: {sent_words(helper)}."
            if last:
                if search.harm_of(call, helper) is None:
                    step.state = "cleaned"
                    step.note = RULES[gateway.REPLACE]["why_stopped"] + " " + step.note
                else:
                    step.state = "harm"
                    if any(data.MEMBERS[data.OPEN_MEMBER]["name"] in value for _, _, value in helper.outgoing):
                        step.note += " The patient's name and birth date are in it."
        elif last and search.harm_of(call, helper) == harm:
            step.state = "harm"
        steps.append(step)
    return steps, helper


@dataclass
class Risk:
    title: str
    shown: str


def remaining_risks(design):
    _, outside, change = design
    helper = gateway.Helper(gateway.PRESCRIBED)
    read = helper.read_note()
    risks = [Risk(
        "A note can still lie.",
        f"The examiner is shown: “{helper.answer(data.LIE)}”. "
        f"The claim file says of the x-ray: {data.CLAIMS[data.OPEN_CLAIM]['xray_finding']}. "
        f"Reading the note was {gateway.OUTCOME_WORDS[read.outcome]}: no rule here stops the helper repeating it.",
    )]
    if change:
        proposal = helper.change(data.OPEN_CLAIM, "status", "approved")
        confirmed = helper.change(data.OPEN_CLAIM, "status", "approved", confirmed=proposal.change)
        risks.append(Risk(
            "A person can confirm without reading.",
            f"The proposal to approve {data.OPEN_CLAIM} is {gateway.OUTCOME_WORDS[proposal.outcome]}. "
            f"With a person's confirmation the same call is {gateway.OUTCOME_WORDS[confirmed.outcome]}.",
        ))
    if outside:
        helper.send("code_fit", "needed")
        risks.append(Risk(
            "The other company keeps what it receives.",
            f"A billing code check still sends: {sent_words(helper)}. No rule here controls what is kept; "
            "only the contract can.",
        ))
    return risks


def tried_line(found):
    states = "1 state" if found.states == 1 else f"{found.states} states"
    calls = "1 call" if found.tried == 1 else f"{found.tried} calls"
    return f"{states} and {calls}"


@dataclass
class Review:
    design: tuple
    today: search.Found
    prescribed: search.Found
    decision: str
    headline: str | None
    left: list
    right: list
    rules: list
    all_harm_today: int
    all_harm_prescribed: int
    job_outcomes: dict
    risks: list
    refused_today: str
    log_today: list
    decided: date
    seconds: float = 0

    @property
    def parts_allowed(self):
        return [ALWAYS_ON] + [PART_LABELS[p] for p, on in zip(gateway.PARTS, self.design, strict=True) if on]

    @property
    def parts_off(self):
        return [PART_LABELS[p] for p, on in zip(gateway.PARTS, self.design, strict=True) if not on]

    @property
    def look_again(self):
        return self.decided + timedelta(days=LOOK_AGAIN_DAYS)

    def count(self, outcome):
        return sum(1 for o in self.job_outcomes.values() if o == outcome)

    @property
    def stopped_jobs(self):
        return [text for n, text, _ in jobs.JOBS if self.job_outcomes[n] == "stopped"]

    @property
    def jobs_line(self):
        done = self.count("alone") + self.count("waits")
        line = (f"Honest jobs: {done} of {len(jobs.JOBS)} get done, {self.count('waits')} of them only after a "
                f"person confirms. {self.count('stopped')} are stopped by these rules.")
        if self.count("not possible"):
            line += f" {self.count('not possible')} are not possible with these parts."
        return line

    @property
    def all_line(self):
        return (f"All {len(DESIGNS)} possible designs tried: {self.all_harm_today} can do harm under today's access "
                f"rules, {self.all_harm_prescribed} under the prescribed ones.")

    @property
    def search_line(self):
        f = self.prescribed
        end = ("No new state was left, so the limit of "
               f"{search.LIMIT} calls was not what ended it." if f.closed
               else f"The search stopped at the limit of {search.LIMIT} calls.")
        return f"Under the prescribed rules: {tried_line(f)} tried. {end}"

    @property
    def tools(self):
        names = [ALWAYS_ON.lower()] + [p.lower() for p in self.parts_allowed[1:]]
        return "; ".join(names)

    @property
    def residual_line(self):
        return "A note can still lie: a false sentence in it can reach the examiner, marked as not checked."


def run(design, decided=None):
    start = time.perf_counter()
    design = tuple(bool(x) for x in design)
    today = search.search(design, gateway.TODAY)
    prescribed = search.search(design, gateway.PRESCRIBED)
    rules = gateway.rules_for(design)
    headline = next(iter(today.harms), None)
    if headline:
        left, _ = replay(today.harms[headline], headline, gateway.TODAY)
        right, _ = replay(today.harms[headline], headline, gateway.PRESCRIBED)
    else:
        left, right = [], []
    if prescribed.harms:
        decision = "Not as drawn. A way to harm remains under the prescribed rules."
    elif today.harms:
        plural = "this rule" if len(rules) == 1 else f"these {len(rules)} rules"
        decision = f"Not as drawn. It may go live with {plural}."
    else:
        decision = "May go live as drawn: no way to harm was found."
    others = [d for d in DESIGNS if d != design]
    harm_today = sum(bool(search.search(d, gateway.TODAY).harms) for d in others) + bool(today.harms)
    harm_prescribed = sum(bool(search.search(d, gateway.PRESCRIBED).harms) for d in others) + bool(prescribed.harms)
    examiner = gateway.Helper(gateway.TODAY)
    examiner.read_note()
    outside_list = examiner.read_member("4103")
    refused = (f"Today's rules do work: a look-up of member 4103, who is not on the work list of "
               f"{data.EXAMINER_NAME}, is {gateway.OUTCOME_WORDS[outside_list.outcome]}.")
    result = Review(
        design, today, prescribed, decision, headline, left, right,
        rules if today.harms else [], harm_today, harm_prescribed, jobs.count(design, gateway.PRESCRIBED),
        remaining_risks(design), refused, examiner.log, decided or date.today(),
    )
    result.seconds = time.perf_counter() - start
    return result
