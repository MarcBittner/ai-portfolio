"""One signed proposal in, four things out. A part with a gap waits with its question; the others go on."""

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from mondaysetup import access, commands
from mondaysetup.billing import Terms, contract_total, end_of_term, line_items, rise_date, schedule
from mondaysetup.facts import load_facts, load_proposal

PARTS = ("contract", "invoices", "mailbox", "folder")
NAMES = {"contract": "contract record", "invoices": "invoice schedule", "mailbox": "mailbox", "folder": "folder"}
STAFF = ["Andre", "Felix", "Jonah", "Keiko", "Marisol", "Noor", "Priya", "Tobias"]
NUMBERS = {0: "None", 1: "One", 2: "Two", 3: "Three", 4: "All four"}
GROUP_OF = {  # which group folder a client goes under, by what the proposal says the client is
    "Schools": ("school", "academy", "montessori"),
    "Churches": ("church", "religious"),
    "Food and shelter": ("food", "shelter", "kitchen", "pantry", "housing"),
    "Arts": ("choir", "museum", "dance", "theatre", "singing", "arts"),
    "Animals": ("animal", "wildlife", "cat charity"),
    "Health": ("health", "hospice", "clinic", "seniors", "recovery", "mediation"),
    "Land": ("land", "garden", "conservation"),
    "Youth": ("youth", "literacy", "lending"),
}


def money(value: Decimal) -> str:
    return f"${value:,.2f}"


def group_for(text: str) -> str:
    about = next((line for line in text.splitlines() if line.startswith("About the client:")), "").lower()
    # "youth theatre" is a theatre and "church school" a school: the first group in the list wins.
    return next((g for g, words in GROUP_OF.items() if any(w in about for w in words)), "Youth")


def _value(facts: dict, key: str):
    return facts[key]["value"] if facts.get(key) else None


def _sources(facts: dict, *pairs) -> list[dict]:
    return [{"label": label, "quote": facts[key]["quote"]} for key, label in pairs if facts.get(key)]


def _part(status="ready", question=None, owner=None, reason=None, **more) -> dict:
    return {"status": status, "question": question, "owner": owner, "reason": reason, "commands": [], **more}


def _waits(gap: tuple[str, str, str], **more) -> dict:
    owner, reason, question = gap
    return _part("waits", question, owner, reason, **more)


def parse_change(facts: dict, change: dict | None) -> tuple[dict, list[str]]:
    """The visitor's one fact, applied by code to the checked facts."""
    if not change:
        return facts, []
    if len(change) != 1:
        raise ValueError("Change one fact at a time.")
    facts, notes = dict(facts), []
    yours = "set by you"
    if "start_date" in change:
        try:
            start = date.fromisoformat(str(change["start_date"]))
        except ValueError:
            raise ValueError("The start date must be a date.") from None
        if not date(2027, 1, 1) <= start <= date(2027, 12, 31):
            raise ValueError("Pick a start date in 2027.")
        facts["start_date"] = {"value": start.isoformat(), "quote": None}
        notes.append(f"Start date {yours}.")
    elif "monthly_fee" in change:
        try:
            fee = Decimal(str(change["monthly_fee"]))
        except InvalidOperation:
            raise ValueError("The monthly fee must be a number.") from None
        if not (fee.is_finite() and 100 <= fee <= 100000 and fee == fee.quantize(Decimal("0.01"))):
            raise ValueError("Pick a monthly fee from $100 to $100,000.")
        facts["monthly_fee_table"] = {"value": float(fee), "quote": None}
        facts["monthly_fee_text"] = None
        notes.append(f"Monthly fee {yours}: {money(fee)}.")
    elif "replace" in change:
        swap = change["replace"] or {}
        out, new = swap.get("out"), swap.get("in")
        team = [m["value"]["name"] for m in facts.get("team", [])]
        if out not in team or new not in STAFF or new in team:
            raise ValueError("Pick a person on the team and one who is not on it yet.")
        facts["team"] = [
            {"value": {**m["value"], "name": new}, "quote": None} if m["value"]["name"] == out else m
            for m in facts["team"]
        ]
        wider = facts.get("wider_access", [])
        facts["wider_access"] = [r for r in wider if r["value"]["person"] != out]
        notes.append(f"{new} takes over from {out}.")
        if len(wider) != len(facts["wider_access"]):
            notes.append(f"The request for a wider folder was for {out}, so it is not carried over.")
    else:
        raise ValueError("Only the start date, the monthly fee or one team member can be changed.")
    return facts, notes


def read_terms(facts: dict) -> tuple[Terms | None, tuple | None]:
    """The billing terms, or the first gap that stops them as (owner, reason, question)."""
    start, term = _value(facts, "start_date"), _value(facts, "term")
    table, text = _value(facts, "monthly_fee_table"), _value(facts, "monthly_fee_text")
    if table is not None and text is not None and Decimal(str(table)) != Decimal(str(text)):
        a, b = money(Decimal(str(table))), money(Decimal(str(text)))
        return None, ("Morgan", "the proposal states two monthly fees",
                      f"Which monthly fee is right: {a} in the fee table or {b} in the text?")
    fee = table if table is not None else text
    discount, hours, rise = _value(facts, "discount"), _value(facts, "hours"), _value(facts, "price_rise")
    gaps = [
        (start is None, "Dana", "the proposal gives no start date", "On which day does service start?"),
        (term is None, "Dana", "the proposal gives no term", "How long does the term run?"),
        (fee is None, "Morgan", "the proposal gives no monthly fee", "What is the monthly fee?"),
        (_value(facts, "invoice_day") is None, "Morgan", "the proposal gives no invoice day",
         "On which day of the month is the invoice dated?"),
        (bool(discount) and discount["percent"] is None, "Morgan", "the proposal gives no size for the discount",
         "How many percent is the discount for the first quarter?"),
        (bool(hours) and hours["rate"] is None, "Morgan", "the proposal gives no rate for extra hours",
         "What does an hour above the limit cost?"),
    ]
    for missing, owner, reason, question in gaps:
        if missing:
            return None, (owner, reason, question)
    def number(x):
        return Decimal(str(x))

    first = date.fromisoformat(start)
    return Terms(
        start=first,
        end=end_of_term(first, term),
        fee=number(fee),
        invoice_day=_value(facts, "invoice_day"),
        setup=number(_value(facts, "setup_fee")) if _value(facts, "setup_fee") else None,
        setup_second=_value(facts, "setup_second_invoice"),
        discount=(number(discount["percent"]), discount["months"]) if discount else None,
        rise=(number(rise["percent"]), date.fromisoformat(rise["priced_on"]), rise["not_before"]) if rise else None,
        hours=(hours["included"], number(hours["rate"])) if hours else None,
    ), None


def contract_part(facts: dict) -> dict:
    start, term = _value(facts, "start_date"), _value(facts, "term")
    notice, renewal = _value(facts, "notice_days"), _value(facts, "renewal_months")
    end = end_of_term(date.fromisoformat(start), term) if start and term else None
    more = {
        "start": start,
        "end": end and end.isoformat(),
        "renewal_months": renewal,
        "renewal_date": (end + timedelta(days=1)).isoformat() if end and renewal else None,
        "notice_days": notice,
        "last_notice_day": (end - timedelta(days=notice)).isoformat() if end and notice else None,
        "quotes": _sources(facts, ("start_date", "Start"), ("term", "Term"), ("renewal_months", "Renewal"),
                           ("notice_days", "Notice")),
    }
    for missing, reason, question in [
        (not start, "the proposal gives no start date", "On which day does service start?"),
        (not term, "the proposal gives no term", "How long does the term run?"),
        (not renewal, "the proposal does not say whether it renews", "Does the agreement renew, and for how long?"),
        (not notice, "the proposal gives no number of days for notice", "How many days of notice stop the renewal?"),
    ]:
        if missing:
            return _waits(("Dana", reason, question), **more)
    return _part(**more)


def invoices_part(facts: dict) -> dict:
    quotes = _sources(
        facts, ("monthly_fee_table", "Fee table"), ("monthly_fee_text", "Fee in the text"), ("invoice_day", "Billing"),
        ("setup_fee", "Set-up fee"), ("setup_second_invoice", "Set-up halves"), ("discount", "Discount"),
        ("price_rise", "Price rise"), ("hours", "Extra hours"), ("start_date", "Start"), ("term", "Term"),
    )
    quotes = [q for q in quotes if q["quote"]]
    terms, gap = read_terms(facts)
    if gap:
        if gap[1] == "the proposal states two monthly fees":
            quotes = [q for q in quotes if q["label"].startswith("Fee")]
        return _waits(gap, quotes=quotes, rows=[], total=None)
    rows = schedule(terms)
    total = contract_total(terms)
    assert sum(r.amount for r in rows) == total, "invoices and contract total differ"
    shown = rows[:12]
    notes = []
    if rise_date(terms):
        notes.append(f"The {terms.rise[0]:g}% rise applies to months from {rise_date(terms).isoformat()} on.")
    if terms.hours:
        notes.append(
            f"Hours above {terms.hours[0]} a month are billed at {money(terms.hours[1])} on the next invoice. "
            "They are not known yet and are not in the total."
        )
    return _part(
        quotes=quotes,
        rows=[{"n": r.n, "date": r.date.isoformat(), "amount": f"{r.amount:.2f}",
               "lines": [{"label": x.label, "amount": f"{x.amount:.2f}"} for x in r.lines]} for r in shown],
        later={"count": len(rows) - len(shown), "amount": f"{sum((r.amount for r in rows[12:]), Decimal(0)):.2f}"},
        total=f"{total:.2f}",
        notes=notes,
    ) | {"commands": [commands.line_item(i) for i in line_items(terms)]}


def _team(facts: dict) -> list[dict]:
    return [m["value"] for m in facts.get("team", [])]


def _team_gap(team: list[dict]) -> tuple | None:
    if not team:
        return ("Sam", "the proposal names nobody on the service team", "Who serves this client?")
    for member in team:
        if member["name"] not in STAFF:
            return ("Sam", f"{member['name']} is not on the staff list", f"Who is {member['name']}?")
    return None


def mailbox_part(facts: dict, client: str) -> dict:
    team, contact = _team(facts), _value(facts, "client_contact")
    people = [m["name"] for m in team]
    quotes = [q for q in _sources(facts, ("client_contact", "Person at the client")) if q["quote"]]
    quotes += [{"label": f"{m['value']['name']} on the team", "quote": m["quote"]} for m in facts.get("team", [])
               if m["quote"]]
    more = {"address": commands.mailbox(client, [])[0]["line"].split()[-1] + "@example.org", "people": people,
            "contact": contact, "quotes": quotes}
    if not contact:
        return _waits(("Dana", "the proposal names no person at the client",
                       f"Who at {client} is the contact for the new mailbox?"), **more)
    gap = _team_gap(team)
    if gap:
        return _waits(gap, **more)
    return _part(**more) | {"commands": commands.mailbox(client, people)}


def folder_part(facts: dict, client: str, group: str) -> dict:
    team = _team(facts)
    wider = [r["value"] for r in facts.get("wider_access", [])]
    quotes = [{"label": f"{m['value']['name']} on the team", "quote": m["quote"]} for m in facts.get("team", [])
              if m["quote"]]
    quotes += [{"label": "Request for a wider folder", "quote": r["quote"]} for r in facts.get("wider_access", [])]
    unknown = next((r for r in wider if access.folder_path(r["folder"]) is None), None)
    plan = access.plan(client, group, team, [r for r in wider if r is not unknown])
    more = {"path": plan.path, "payroll": plan.payroll, "may_open": plan.may_open, "opened": plan.opened,
            "quotes": quotes}
    gap = _team_gap(team)
    if unknown:
        gap = gap or ("You", "a folder it asks for does not exist", f"Which folder is meant by {unknown['folder']}?")
    if plan.refused:
        others = sorted({o["client"] for o in plan.opened})
        asked = " and ".join(f"{r['person']} to the {r['folder']} folder" for r in wider)
        return _part(
            "refused",
            f"May {wider[0]['person']} have only this client's folder instead? "
            f"The proposal asks for access for {asked}.",
            "You",
            f"it would open the files of {len(others)} other client{'s' if len(others) > 1 else ''}",
            **more,
        )
    if gap:
        return _waits(gap, **more)
    people = [m["name"] for m in team]
    return _part(**more) | {"commands": commands.folder(client, group, people, plan.payroll)}


def headline(parts: dict) -> str:
    ready = sum(p["status"] == "ready" for p in parts.values())
    if ready == 4:
        return "All four are ready for Monday."
    clauses = []
    for name in PARTS:
        part = parts[name]
        who = "you" if part["owner"] == "You" else part["owner"]
        if part["status"] == "waits":
            clauses.append(f"the {NAMES[name]} waits for {who}, since {part['reason']}")
        elif part["status"] == "refused":
            clauses.append(f"the {NAMES[name]} plan is refused, since {part['reason']}")
    return f"{NUMBERS[ready]} of four {'is' if ready == 1 else 'are'} ready; " + "; ".join(clauses) + "."


def build(facts: dict, text: str) -> dict:
    client = _value(facts, "client_name") or "Unnamed client"
    parts = {
        "contract": contract_part(facts),
        "invoices": invoices_part(facts),
        "mailbox": mailbox_part(facts, client),
        "folder": folder_part(facts, client, group_for(text)),
    }
    parts["contract"]["commands"] = [commands.deal(client, parts["invoices"]["total"])]
    if parts["contract"]["status"] != "ready":
        parts["contract"]["commands"] = []
    return {"client": client, "headline": headline(parts), "parts": parts}


def differences(before: dict, after: dict) -> list[str]:
    changed = []
    b, a = before["parts"], after["parts"]
    changed += [f"status:{name}" for name in PARTS if b[name]["status"] != a[name]["status"]]
    for key in ("start", "end", "renewal_date", "last_notice_day"):
        if b["contract"][key] != a["contract"][key]:
            changed.append(f"contract:{key}")
    old = {r["n"]: r for r in b["invoices"]["rows"]}
    changed += [f"invoice:{r['n']}" for r in a["invoices"]["rows"] if old.get(r["n"]) != r]
    if b["invoices"]["total"] != a["invoices"]["total"]:
        changed.append("invoices")
    changed += [f"folder:{p}" for p in sorted(set(b["folder"]["may_open"]) ^ set(a["folder"]["may_open"]))]
    changed += [f"mailbox:{p}" for p in sorted(set(b["mailbox"]["people"]) ^ set(a["mailbox"]["people"]))]
    return changed


def set_up(proposal_id: str, change: dict | None = None) -> dict:
    text = load_proposal(proposal_id)
    facts = load_facts(proposal_id)
    changed_facts, notes = parse_change(facts, change)
    result = build(changed_facts, text)
    before = build(facts, text) if change else result
    result["changed"] = differences(before, result) if change else []
    result["notes"] = notes
    result["id"] = proposal_id
    result["team"] = [m["name"] for m in _team(changed_facts)]
    result["monthly_fee"] = _value(changed_facts, "monthly_fee_table")
    result["start_date"] = _value(changed_facts, "start_date")
    return result
