"""Decisions, approval and writes for one handover. The whole state is in the case, so a restart loses nothing."""
import hashlib
import json
import re
from datetime import UTC, date, datetime

from . import facts
from .model import FAULTS, FIELDS, Case, Claim, Doc, Entry, Systems

STEPS = {
    "crm": ("Update the deal", "CRM", "deal"),
    "project": ("Create the onboarding project", "Onboarding tool", "projects"),
    "billing": ("Create the subscription", "Billing", "subscriptions"),
    "email": ("Save the welcome email as a draft", "Mailbox", "drafts"),
}
CRM_FIELDS = ("customer", "plan", "seats", "term_months", "annual_value", "start_date", "go_live", "contact")
CONTRACT = re.compile(r"order form|contract|agreement|statement of work", re.I)


class Refused(ValueError):
    pass


def new(case_id: str, docs: list[Doc], fault: str = "saved_then_timeout") -> Case:
    ids = [d.id for d in docs]
    if len(set(ids)) != len(ids) or "crm" in ids:
        raise Refused("Two documents share one id")
    return Case(id=case_id, docs=docs, fault=fault)


def say(case: Case, text: str):
    case.log = [*case.log[-199:], f"{datetime.now(UTC):%H:%M:%S} {text}"]


def contract_docs(case: Case) -> set[str]:
    return {d.id for d in case.docs if CONTRACT.search(d.name)}


def covers(case: Case, c: Claim) -> str:
    """The item in the "Included" line of the signed paper that this promise names."""
    signed = " ".join(facts.flat(d.text) for d in case.docs if d.id in contract_docs(case))
    phrases = [p.strip() for line in re.findall(r"included?:\s*([^\n]+?)(?=\s\w+: |$)", signed) for p in line.split(",")]
    return next((p for p in phrases if p and p in facts.flat(str(c.value))), "")


def promise_state(case: Case, c: Claim) -> str:
    if covers(case, c):
        return "in the contract"
    return {"keep": "kept", "refuse": "refused"}.get(case.promises.get(str(c.value), ""), "open")


def values(case: Case) -> dict:
    out = {}
    for name in FIELDS:
        found = {c.value for c in case.claims if c.field == name}
        if name in case.picks:
            out[name] = case.picks[name]
        elif len(found) == 1:
            out[name] = found.pop()
    return out


def changed(case: Case) -> bool:
    """A colleague changed the deal in the CRM after the papers were read."""
    return any(c.doc == "crm" for c in case.claims)


def unpriced(case: Case) -> tuple[int, int, int] | None:
    """Seats to set up, seats signed and the signed price, when the two seat numbers differ."""
    now, signed = values(case), contract_docs(case)
    agreed = next((c.value for c in case.claims if c.field == "seats" and c.doc in signed), None)
    price = next((c.value for c in case.claims if c.field == "annual_value" and c.doc in signed), None)
    if not agreed or not price or "seats" not in now or now["seats"] == agreed or now.get("annual_value") != price:
        return None
    return now["seats"], agreed, price


def questions(case: Case) -> list[dict]:
    names = {d.id: d.name for d in case.docs} | {"crm": "The CRM, as it is now"}
    signed, now, out = contract_docs(case), values(case), []
    for name, label in FIELDS.items():
        claims = [c for c in case.claims if c.field == name]
        options = [{"value": c.value, "doc": c.doc, "from": names.get(c.doc, c.doc), "quote": c.quote} for c in claims]
        why = ""
        if name == "seats" and changed(case) and name not in case.picks:
            why = "A colleague changed the seats in the CRM after the papers were read. Choose the number that is right."
        elif name not in now:
            why = "The papers disagree." if claims else "No paper gives an amount in US dollars." if name == "annual_value" else "No paper says it."
        elif name == "go_live" and now.get("start_date", "") > now["go_live"]:
            why = f"Go-live is before the contract starts on {now['start_date']}."
        if why:
            contract = next((c.value for c in claims if c.doc in signed), None)
            out.append({"id": name, "label": label, "why": why, "options": options, "contract": contract})
    if extra := unpriced(case):
        seats, agreed, price = extra
        if "billing" not in case.picks:
            more = round(price / agreed * seats)
            out.append({"id": "billing", "label": "What billing charges", "contract": None, "options": [
                {"value": "signed", "label": f"Bill the signed {agreed} seats, ${price:,} a year", "from": "", "doc": "", "quote": ""},
                {"value": "same_rate", "label": f"Bill {seats} seats at the signed price per seat, ${more:,} a year", "from": "", "doc": "",
                 "quote": ""}],
                "why": f"The signed price is for {agreed} seats, and {seats} will be set up."})
    for c in case.claims:
        if c.field == "promise" and promise_state(case, c) == "open":
            out.append({"id": f"promise:{c.value}", "label": "Promise that is not in the order form", "why": "The papers say we will do this.",
                        "options": [{"value": c.value, "doc": c.doc, "from": names.get(c.doc, c.doc), "quote": c.quote}], "contract": None})
    return out


def to_customer(promise: str) -> str:
    """The notes speak about the customer, the email speaks to the customer."""
    return re.sub(r"\bthem\b", "you", re.sub(r"\btheir\b", "your", promise, flags=re.I), flags=re.I)


def payloads(case: Case) -> dict[str, dict]:
    v = values(case)
    keep = [str(c.value) for c in case.claims if c.field == "promise" and promise_state(case, c) in ("kept", "in the contract")]
    keep = list(dict.fromkeys(keep))
    no = list(dict.fromkeys(str(c.value) for c in case.claims if c.field == "promise" and promise_state(case, c) == "refused"))
    seats, price = v["seats"], v["annual_value"]
    if extra := unpriced(case):
        seats, price = (extra[1], extra[2]) if case.picks["billing"] == "signed" else (seats, round(extra[2] / extra[1] * seats))
    first = str(v["contact"]).split()[0]
    start, live = (f"{(d := date.fromisoformat(str(v[k]))).day} {d:%B %Y}" for k in ("start_date", "go_live"))
    body = (f"Hi {first},\n\nWelcome. Your {v['plan']} plan starts on {start} with {v['seats']} seats, and we plan to go live on "
            f"{live}.")
    if keep:
        body += "\n\nWe will also:\n" + "\n".join(f"- {to_customer(k)}" for k in keep)
    if no:
        body += "\n\nTo be clear, this is not part of your contract: " + "; ".join(map(to_customer, no)) + ". We are glad to talk about it."
    return {
        "crm": {k: v[k] for k in CRM_FIELDS} | {"annual_value": price, "stage": "Handed over"},
        "project": {"name": f"Onboarding {v['customer']}", "go_live": v["go_live"], "seats": v["seats"], "commitments": keep},
        "billing": {"customer": v["customer"], "plan": v["plan"], "seats": seats, "annual_value": price,
                    "start_date": v["start_date"], "term_months": v["term_months"]},
        "email": {"to": v["contact"], "subject": f"Welcome, {v['customer']}", "body": body},
    }


def code(case: Case) -> str:
    """A fingerprint of what would be written. An approval holds for this and nothing else."""
    return hashlib.sha256(json.dumps(payloads(case), sort_keys=True).encode()).hexdigest()[:16]


def view(case: Case) -> dict:
    asks = questions(case) if case.claims or case.read_by else []
    ready = bool(case.read_by) and not asks
    todo = payloads(case) if ready else {}
    done = {e.step: e for e in case.ledger}
    if not case.read_by:
        stage = "read"
    elif asks:
        stage = "decide"
    elif not case.approved:
        stage = "approve"
    elif len(done) == len(STEPS) and all(e.state == "done" for e in done.values()):
        stage = "done"
    else:
        stage = "check" if case.ledger else "run"
    steps = [{"id": s, "title": STEPS[s][0], "system": STEPS[s][1], "payload": done[s].payload if s in done else p,
              "state": done[s].state if s in done else "waiting", "note": done[s].note if s in done else "",
              "key": done[s].key if s in done else "", "tries": done[s].tries if s in done else 0} for s, p in todo.items()]
    now, asked = values(case), {q["id"] for q in asks}
    names = {d.id: d.name for d in case.docs} | {"crm": "The CRM"}
    rows = []
    for name, label in FIELDS.items():
        proof = next((c for c in case.claims if c.field == name and c.value == now.get(name)), None)
        rows.append({"id": name, "label": label, "value": now.get(name), "open": name in asked, "picked": name in case.picks,
                     "from": names.get(proof.doc, "") if proof else "typed by a person" if name in case.picks else "",
                     "quote": proof.quote if proof else ""})
    promises = [{"value": c.value, "state": promise_state(case, c), "covers": covers(case, c), "quote": c.quote, "from": names.get(c.doc, "")}
                for c in case.claims if c.field == "promise"]
    s = case.systems
    left = {"projects": len(s.projects), "subscriptions": len(s.subscriptions), "drafts": len(s.drafts)}
    return {"stage": stage, "questions": asks, "facts": rows, "promises": promises, "steps": steps, "code": code(case) if ready else "",
            "left": left, "plain": case.plain, "changed": changed(case), "billing": case.picks.get("billing", ""), "faults": FAULTS}


def act(case: Case, name: str, args: dict, visitor: str = "") -> Case:
    case = case.model_copy(deep=True)
    if case.ledger and name in ("read", "pick", "promise", "reopen", "approve", "fault"):
        raise Refused("Writing has already begun, so the answers are closed. Start again to change them")
    handler = {"read": _read, "pick": _pick, "promise": _promise, "reopen": _reopen, "approve": _approve, "fault": _fault, "run": _run}.get(name)
    if handler is None:
        raise Refused("There is no such action")
    if name == "read":
        _read(case, visitor, args.get("by") == "rules")
    else:
        handler(case, args)
    return case


def _read(case: Case, visitor: str, rules_only: bool = False):
    got = facts.read(case.docs, visitor, rules_only=rules_only)
    case.claims, case.read_by, case.dropped, case.sent_to_model = got.claims, got.by, got.dropped, got.sent
    case.picks, case.promises, case.approved = {}, {}, ""
    case.systems = Systems(deal={"stage": "Closed won", "seats": next((c.value for c in got.claims if c.field == "seats"), None)})
    case.seen_version = case.systems.deal_version
    say(case, f"Read {len(case.docs)} documents: {len(got.claims)} facts, {len(got.dropped)} dropped.")


def _open(case: Case):
    if not case.read_by:
        raise Refused("Read the documents first")


def _pick(case: Case, args: dict):
    _open(case)
    name, value = args.get("field"), args.get("value")
    if name == "billing" and unpriced(case) and value in ("signed", "same_rate"):
        case.picks["billing"], case.approved = value, ""
        say(case, "Billing: the signed seats and price." if value == "signed" else "Billing: all seats at the signed price per seat.")
        return
    if name not in FIELDS:
        raise Refused("There is no such field")
    label = FIELDS[name]
    if name in facts.WHOLE:
        text = str(value).replace(",", "").strip()
        if not re.fullmatch(r"\d{1,10}", text) or int(text) == 0:
            raise Refused(f"{label} must be a whole number, at least 1 and at most 10 digits long")
        value = int(text)
    elif name in facts.DAYS:
        found = facts.dates(str(value))
        if not found:
            raise Refused(f"{label} must be a date, such as 2027-02-22")
        value = found[0]
        other = values(case).get("start_date" if name == "go_live" else "go_live")
        if name == "go_live" and other and value < other:
            raise Refused(f"Go-live cannot be before the contract starts on {date.fromisoformat(other):%d %B %Y}")
    else:
        value = str(value or "").strip()
        if not 0 < len(value) <= 80:
            raise Refused(f"{label} needs 1 to 80 characters")
    if case.picks.get(name) != value:
        case.picks.pop("billing", None)
    case.picks[name] = value
    case.approved = ""
    say(case, f"{label} set to {value} by a person.")


def _promise(case: Case, args: dict):
    _open(case)
    value, answer = args.get("value"), args.get("answer")
    if answer not in ("keep", "refuse") or not any(c.field == "promise" and c.value == value for c in case.claims):
        raise Refused("There is no such promise")
    case.promises[value] = answer
    case.approved = ""
    say(case, f"Promise {'kept' if answer == 'keep' else 'refused'}: {value}.")


def _reopen(case: Case, args: dict):
    asked = str(args.get("id") or "")
    if case.promises.pop(asked.removeprefix("promise:"), None) is None and case.picks.pop(asked, None) is None:
        raise Refused("There is no answer to take back")
    case.approved = ""
    say(case, f"Answer taken back: {asked}.")


def _approve(case: Case, args: dict):
    if not case.read_by or questions(case):
        raise Refused("Every open decision needs an answer first")
    if args.get("code") != code(case):
        raise Refused("The values have changed since they were shown. Look at them again, then approve")
    who = str(args.get("name") or "").strip()[:60]
    if not who:
        raise Refused("Type the name of the person who approves")
    case.approved, case.approver = code(case), who
    say(case, f"{who} approved four writes, code {case.approved}.")


def _fault(case: Case, args: dict):
    if args.get("fault") not in FAULTS:
        raise Refused("There is no such fault")
    case.fault, case.fault_used = args["fault"], False


def spoken(system: str) -> str:
    return "the onboarding tool" if system == "Onboarding tool" else system.lower()


def _store(case: Case, step: str) -> list:
    return getattr(case.systems, STEPS[step][2])


def _run(case: Case, _: dict):
    if view(case)["stage"] == "done":
        raise Refused("This handover is already done")
    if not case.approved or questions(case) or case.approved != code(case):
        raise Refused("Nothing is written until the values are approved")
    for step, payload in payloads(case).items():
        entry = next((e for e in case.ledger if e.step == step), None)
        if entry and entry.state == "done":
            continue
        if entry:
            if not _look_up(case, entry):
                return
            if entry.state == "done":
                continue
            entry.tries, entry.state = entry.tries + 1, "sent"
        else:
            entry = Entry(step=step, key=f"{case.id}:{step}:{case.approved}", state="sent", payload=payload)
            case.ledger.append(entry)  # stored before the call, so that a crash leaves a trace
        if not _send(case, entry):
            return
    say(case, "All four writes are confirmed.")


def _look_up(case: Case, e: Entry) -> bool:
    """Asks the system whether an unanswered write arrived. A plain script would send it again."""
    title, system, kind = STEPS[e.step]
    if e.step == "crm":
        saved = case.systems.deal.get("handover_key") == e.key
    else:
        case.plain[kind] = len(_store(case, e.step)) + 1
        saved = any(row["key"] == e.key for row in _store(case, e.step))
    if saved:
        e.state, e.note = "done", f"Asked {spoken(system)} for this key and found it. Not sent again."
        say(case, f"{title}: found under its key, not sent again.")
    else:
        e.note = f"Asked {spoken(system)} for this key and found nothing, so it was sent again."
        say(case, f"{title}: not found under its key, sent again.")
    return True


def _send(case: Case, e: Entry) -> bool:
    title, system, _ = STEPS[e.step]
    fault = "" if case.fault_used else case.fault
    if e.step == "crm":
        return _send_crm(case, e, fault)
    if fault == "timeout_before_save" and e.step == "project":
        return _stop(case, e, "unknown", f"The {system.lower()} did not answer. It may or may not have saved this.")
    if not any(row["key"] == e.key for row in _store(case, e.step)):
        _store(case, e.step).append({**e.payload, "key": e.key})
    if fault == "saved_then_timeout" and e.step == "project":
        return _stop(case, e, "unknown", f"The {system.lower()} did not answer. It may or may not have saved this.")
    if fault == "crash_after_billing" and e.step == "billing":
        return _stop(case, e, "sent", "The agent stopped after sending this and before it heard back.")
    e.state = "done"
    e.note = e.note or f"{system} confirmed it."
    say(case, f"{title}: confirmed.")
    return True


def _stop(case: Case, e: Entry, state: str, note: str) -> bool:
    e.state, e.note, case.fault_used = state, note, True
    say(case, f"{STEPS[e.step][0]}: {note}")
    return False


def _send_crm(case: Case, e: Entry, fault: str) -> bool:
    s = case.systems
    if fault == "colleague_edits_deal":
        s.deal = {**s.deal, "seats": 135}
        s.deal_version += 1
        case.fault_used = True
    if s.deal_version != case.seen_version:
        # The CRM refuses a write that was prepared from an older version of the deal.
        case.ledger, case.approved, case.seen_version = [], "", s.deal_version
        case.picks.pop("seats", None)
        case.picks.pop("billing", None)
        case.claims = [c for c in case.claims if c.doc != "crm"]
        case.claims.append(Claim(field="seats", value=s.deal["seats"], doc="crm", quote=f"Seats: {s.deal['seats']}, changed by a colleague"))
        say(case, "Update the deal: refused, because a colleague changed it after it was read. Nothing was written.")
        return False
    s.deal = {**s.deal, **e.payload, "handover_key": e.key}
    s.deal_version += 1
    case.seen_version = s.deal_version
    e.state, e.note = "done", "The CRM confirmed it."
    say(case, "Update the deal: confirmed.")
    return True
