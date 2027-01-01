"""From alert lines to mails to people, then four questions, each with the line it rests on."""

import json
from datetime import UTC, date, datetime, timedelta
from importlib import resources
from zoneinfo import ZoneInfo

from slipcheck import notes

OFFICE = ZoneInfo("America/Los_Angeles")
WINDOWS = {30: "30-day", 90: "90-day", 365: "12-month"}
# The Purview DLP alerts dashboard shows 30 days; the record of earlier cases is kept here.
ALERT_LIST_DAYS = 30
ORDINALS = {2: "second", 3: "third", 4: "fourth", 5: "fifth"}


def data(name):
    return resources.files("slipcheck").joinpath("data", *name.split("/")).read_bytes()


def load_main():
    folder = resources.files("slipcheck").joinpath("data", "case1142")
    docs = {p.name: json.loads(p.read_bytes()) for p in folder.iterdir() if p.name.endswith(".json")}
    mails = [docs[n] for n in sorted(docs) if n.startswith("mail-")]
    return {
        "events": [docs[n] for n in sorted(docs) if n.startswith("alert-line-")],
        "trace": [docs[n] for n in sorted(docs) if n.startswith("delivery-line-")],
        "mail": {m["MessageID"]: m for m in mails},
        "staff": docs["staff-list.json"]["staff"],
        "clients": docs["client-list.json"]["clients"],
        "partners": docs["client-list.json"]["partners"],
        "files": docs["file-register.json"]["files"],
        "record": docs["case-record.json"]["entries"],
        "today": "2026-11-16",
    }


def when(stamp):
    parsed = datetime.fromisoformat(stamp)
    return parsed.replace(tzinfo=parsed.tzinfo or UTC).astimezone(OFFICE)


def clock(moment):
    return moment.strftime("%I:%M %p").lstrip("0")


def day_name(day):
    return f"{day:%B} {day.day}"


def read_mails(bundle):
    """One entry per message id, whatever the number of alert lines."""
    people = {s["account"]: s for s in bundle["staff"]}
    grouped = {}
    for event in bundle["events"]:
        grouped.setdefault(event["ExchangeMetaData"]["MessageID"], []).append(event)
    return [read_mail(bundle, people, message_id, lines) for message_id, lines in grouped.items()]


def read_mail(bundle, people, message_id, lines):
    meta = lines[0]["ExchangeMetaData"]
    mail = bundle["mail"].get(message_id, {})
    attachment = (mail.get("Attachments") or [{}])[0]
    held = bundle["files"].get(attachment.get("sha256"), {})
    acting = lines[0].get("UserId") or ""
    sender = people.get(acting)
    to = [*meta.get("To", []), *meta.get("CC", []), *meta.get("BCC", [])]
    delivery = [t for t in bundle["trace"] if t["MessageId"] == message_id]
    left = None if not delivery else any(t["Status"] == "Delivered" for t in delivery)

    client = next((c for c in bundle["clients"] if c["name"] == held.get("client")), None)
    current = [c["address"] for c in client["contacts"] if not c["left"]] if client else []
    known = bool(to) and all(a in current or a in bundle["partners"] for a in to)
    gone = [c["address"] for c in client["contacts"] if c["left"]] if client else []
    private = bool(sender) and all(a == sender.get("private_address") for a in to)
    about = [r for r in bundle["record"] if r["about_message_id"] == message_id]
    kinds = {r["kind"]: r for r in about}
    override = next((line["ExceptionInfo"] for line in lines if line.get("ExceptionInfo")), None)
    sent = when(meta["Sent"])
    return {
        "id": message_id,
        "account": sender["account"] if sender else None,
        "acting": acting,
        "from": meta["From"],
        "to": to,
        "sent": sent,
        "day": sent.date(),
        "lines": len(lines),
        "subject": meta.get("Subject", ""),
        "file_sha": attachment.get("sha256"),
        "file_name": attachment.get("name"),
        "file": held,
        "client": held.get("client"),
        "client_data": bool(held.get("client")),
        "known": known,
        "left_contact": any(a in gone for a in to),
        "private": private,
        "left": left,
        "delivered_at": when(delivery[0]["Received"]) if left else None,
        "delivery": delivery,
        "override": override,
        "approved": "approved_override" in kinds,
        "closed_nothing": "closed_nothing" in kinds,
        "talk": kinds.get("talk"),
        "events": lines,
    }


def current_intent(bundle, mails):
    """A blocked try and its second send are one intent: same person, file and recipients on one day."""
    today = date.fromisoformat(bundle["today"])
    now = [m for m in mails if m["day"] == today]
    now.sort(key=lambda m: (m["left"] is True, m["sent"]))
    chosen = now[-1]
    same = [m for m in now if (m["acting"], m["file_sha"], m["to"]) == (chosen["acting"], chosen["file_sha"], chosen["to"])]
    return chosen, same


def why_not_counted(m):
    if m["left"] is None:
        return "the delivery log has no line"
    if not m["left"]:
        return "it was stopped and did not leave"
    if not m["client_data"]:
        return "own payslip, no client data" if m["file"].get("staff_owner") else "no client data in it"
    if m["known"]:
        return "it went to the client's own contact or an approved partner"
    if m["approved"]:
        return "an approved override"
    if m["closed_nothing"]:
        return "later closed as nothing"
    return None


def earlier_mails(mails, chosen, intent, window):
    out = []
    ids = {m["id"] for m in intent}
    for m in sorted(mails, key=lambda m: m["sent"]):
        if m["id"] in ids or m["account"] != chosen["account"] or m["sent"] >= chosen["sent"]:
            continue
        reason = why_not_counted(m)
        days = (chosen["day"] - m["day"]).days
        talk = m["talk"]
        counts = reason is None and talk is not None and days <= window
        if reason is None and talk is None:
            reason = "nobody talked with them about it"
        elif reason is None:
            note = f"{days} days ago, talk on {day_name(date.fromisoformat(talk['date']))}"
            if talk["account"] != m["account"]:
                note += " (the talk note names another account; it points to this mail)"
            reason = note if counts else f"{note}: older than the rule"
        out.append({"mail": m, "days": days, "counts": counts, "talked": talk is not None and why_not_counted(m) is None,
                    "reason": reason})
    return out


def headline(verdict, person, prior, window, chosen):
    counted = [p for p in prior if p["counts"]]
    if verdict == "repeat":
        days = max(p["days"] for p in counted)
        talk = date.fromisoformat(max(counted, key=lambda p: p["mail"]["sent"])["mail"]["talk"]["date"])
        number = ORDINALS.get(len(counted) + 1, f"number {len(counted) + 1}")
        his = {"she": "Her", "he": "His"}.get(person["pronoun"], "Their")
        return f"Repeat: the {number} time in {days} days, after a talk in {talk:%B}. {his} manager has to know."
    him = {"she": "her", "he": "him"}.get(person["pronoun"], "them")
    whose = {"she": "her", "he": "his"}.get(person["pronoun"], "their")
    if any(p["talked"] for p in prior):
        return f"Slip: by the {WINDOWS[window]} rule, a first time. Coach {him}; {whose} manager is not told."
    return f"Slip: the first time. Coach {him}."


def judge(bundle, window):
    mails = read_mails(bundle)
    chosen, intent = current_intent(bundle, mails)
    people = {s["account"]: s for s in bundle["staff"]}
    person = people.get(chosen["account"])
    prior = earlier_mails(mails, chosen, intent, window) if person else []
    wrong_place = chosen["client_data"] and not chosen["known"]
    missing = None

    if person and person.get("notice_given") and wrong_place:
        verdict, title = "hr_legal", "This case goes to HR and Legal."
    elif chosen["left"] is False:
        verdict, title = "nothing_wrong", "The mail was stopped and did not leave. Nothing to coach."
    elif chosen["known"]:
        verdict, title = "nothing_wrong", "It went to a right recipient. Nothing to coach."
    elif not chosen["client_data"]:
        verdict, title = "nothing_wrong", "No client data was in it. Nothing to coach."
    elif chosen["approved"]:
        verdict, title = "nothing_wrong", "The override was approved before it left. Nothing to coach."
    elif chosen["left"] is None:
        verdict, missing = "not_recorded", "a delivery log line for this message"
        title = "The record does not say whether it left. No note is written."
    elif not person:
        verdict, missing = "not_recorded", "UserId"
        title = "The record does not say who sent it. No note is written."
    else:
        verdict = "repeat" if any(p["counts"] for p in prior) else "slip"
        title = headline(verdict, person, prior, window, chosen)

    days = max((p["days"] for p in prior if p["counts"]), default=None)
    if days is None:
        days = max((p["days"] for p in prior if p["talked"]), default=None)
    result = {"verdict": verdict, "headline": title, "missing": missing, "window": window, "days": days,
              "notes": [], "facts": facts(bundle, chosen, person), "lines": len(bundle["events"]), "mails": len(mails)}
    if verdict == "hr_legal":
        return result
    result["counting"] = 1 + sum(p["counts"] for p in prior) if verdict in ("slip", "repeat") else 0
    result.update(alert_list(bundle))
    result["history"] = history(prior, intent)
    result["questions"] = questions(chosen, person, prior)
    if wrong_place and chosen["left"] is not False:
        result["legal"] = legal(chosen, person)
    if verdict in ("slip", "repeat"):
        result["notes"] = notes.write(verdict, result["facts"], person, people, prior, chosen)
    return result


def facts(bundle, m, person):
    original = m["file"].get("name")
    return {
        "sender": person["name"] if person else None,
        "role": person["role"] if person else None,
        "from": m["from"],
        "file": m["file_name"],
        "renamed_from": original if original and original != m["file_name"] else None,
        "client": m["client"],
        "people": m["file"].get("people"),
        "holds": m["file"].get("holds", []),
        "to": m["to"],
        "to_what": ("the sender's own private address" if m["private"] else
                    "the client's contact" if m["known"] else
                    "a former contact who has left the client" if m["left_contact"] else
                    "an address no client or partner list knows"),
        "date": day_name(m["day"]),
        "sent": clock(m["sent"]),
        "left": m["left"],
        "delivered": clock(m["delivered_at"]) if m["delivered_at"] else None,
    }


def alert_list(bundle):
    horizon = date.fromisoformat(bundle["today"]) - timedelta(days=ALERT_LIST_DAYS)
    days = [when(e["ExchangeMetaData"]["Sent"]).date() for e in bundle["events"]]
    return {"lines_in_30_days": sum(d >= horizon for d in days),
            "lines_missed": [day_name(d) for d in sorted({d for d in days if d < horizon})]}


def history(prior, intent):
    rows = [{"date": day_name(p["mail"]["day"]), "lines": p["mail"]["lines"], "counts": p["counts"],
             "why": p["reason"]} for p in prior]
    rows.append({"date": day_name(intent[0]["day"]), "lines": sum(m["lines"] for m in intent), "counts": True,
                 "why": "this mail"})
    return rows


def questions(m, person, prior):
    if m["left"] is None:
        left, left_from = "The record does not say.", "Delivery log: no line for this mail."
    else:
        line = m["delivery"][0]
        left = f"Yes, delivered at {clock(m['delivered_at'])}." if m["left"] else "No, it was stopped."
        left_from = f"Delivery log, {clock(when(line['Received']))} Pacific: {line['Status']}, to {', '.join(m['to'])}"
    known = "Yes." if m["known"] else "No. It is on no client's contact list and no partner list."
    if m["private"]:
        known += " The staff list has it as the sender's private address."
    data_of = (f"{m['client']}: {m['file']['people']} people, {' and '.join(m['file']['holds'])}."
               if m["client_data"] else "Not a client's.")
    talked = [p for p in prior if p["talked"]]
    if not person:
        before, before_from = "Unknown: nobody is named.", "Alert line: the field UserId names no person."
    elif talked:
        last = talked[-1]
        held = day_name(date.fromisoformat(last["mail"]["talk"]["date"]))
        before = f"Yes, on {held}."
        before_from = f"Case record, {held}: talk about the mail of {day_name(last['mail']['day'])}."
    else:
        before, before_from = "No talk on record.", "Case record: no talk about an earlier mail of this account."
    renamed = m["file"].get("name") != m["file_name"]
    return [
        {"q": "Did it leave?", "a": left, "from": left_from},
        {"q": "Is the recipient known to that client, or a partner?", "a": known,
         "from": f"Alert line, {clock(m['sent'])} Pacific: To {', '.join(m['to'])}"},
        {"q": "Whose data is in it?", "a": data_of,
         "from": f"File list: the fingerprint of {m['file_name']} is that of {m['file'].get('name')}." if renamed
         else f"File list: {m['file_name']}, matched by its fingerprint."},
        {"q": "A talk about the same thing before?", "a": before, "from": before_from},
    ]


def legal(m, person):
    return [
        {"label": "Which data", "value": " and ".join(m["file"]["holds"])},
        {"label": "How many people", "value": f"{m['file']['people']} (rows in the file), at {m['client']}"},
        {"label": "Who received it", "value": ", ".join(m["to"]) + (
            ", the sender's private mailbox at an outside provider" if m["private"] else "")},
        {"label": "Was it opened", "value": "UNKNOWN. A delivery log cannot show that."},
        {"label": "Done to limit it", "value": "Nothing confirmed yet. A note asking to delete is ready, not sent."},
        {"label": "Health privacy rules", "value": "Whether they apply to this file is for Legal."},
        {"label": "Cybersecurity incident", "value": "not determined yet. Legal decides."},
    ]
