"""What a coordinator may see and do, decided in code."""
import copy
from datetime import date

from . import data


class Refused(Exception):
    pass


def new_desk() -> dict:
    return {"members": copy.deepcopy(data.MEMBERS), "slots": list(data.SLOTS),
            "contacts": {c["id"]: dict(c, verified=False, status="Open", outcome="", next="", ref="", signed=None,
                                       draft=None)
                         for c in data.CONTACTS}}


def contact(desk: dict, cid: str) -> dict:
    if cid not in desk["contacts"]:
        raise Refused("No such contact")
    return desk["contacts"][cid]


def verify(desk: dict, cid: str, first: str, second: str) -> None:
    c = contact(desk, cid)
    m = desk["members"][c["member"]]
    if c["who"] == "provider":
        ok = first.strip().upper() == data.PROVIDER_CODES[cid] and second.strip() == m["dob"]
    else:
        ok = first.strip() == m["dob"] and second.strip() == m["zip"]
    if not ok:
        raise Refused("Identity check failed. The chart stays closed.")
    c["verified"] = True


def act(desk: dict, cid: str, values: dict, today: date | None = None) -> str:
    c = contact(desk, cid)
    kind = c["kind"]
    # Safety comes before the identity check: a caller at risk is never held at verification.
    if not c["verified"] and kind != "crisis":
        raise Refused("Verify identity first")
    if c["status"] != "Open":
        raise Refused("This contact already has an outcome")
    missing = [f["label"] for f in data.FIELDS[kind] if not str(values.get(f["name"], "")).strip()]
    if missing:
        raise Refused(f"Ask for: {', '.join(missing)}")
    for f in data.FIELDS[kind]:
        if "options" in f and values[f["name"]] not in f["options"]:
            raise Refused(f"Choose one of the listed options for {f['label']}")
    m = desk["members"][c["member"]]
    status, nxt = "Done", "None"
    if kind == "reschedule":
        slot = values["slot"]
        if slot not in desk["slots"]:
            raise Refused("That time was just taken")
        desk["slots"].remove(slot)
        m["appointments"] = [f"Therapy, Dr. Osei, {slot}"]
        outcome = f"Therapy appointment moved from Thu 10:00 to {slot} and read back to the member"
    elif kind == "tech":
        if values["step"].startswith("None"):
            status, nxt = "Escalated", "Technical team to call the member before the Friday session"
            outcome = "Video visit still shows a black screen after all steps; escalated"
        else:
            outcome = f"Video visit fixed: {values['step'].lower()}"
    elif kind == "rx":
        status, nxt = "Waiting", "Dr. Lin to sign the authorization form"
        outcome = (f"Prior authorization form for {values['medication']} sent to {values['prescriber']}; "
                   f"pharmacy {values['pharmacy']}, last filled {values['last_filled']}")
    elif kind == "release":
        covered = any(x["recipient"].startswith(data.RELEASE_TARGET) and x["expires"] >= str(today or date.today())
                      for x in m["consents"])
        if values["decision"] == "Send records now":
            if not covered:
                raise Refused(f"Blocked: no signed consent on file names {data.RELEASE_TARGET}")
            outcome = f"Records released to {data.RELEASE_TARGET}"
        else:
            status, nxt = "Waiting", "Member to sign the consent form, then release the records"
            outcome = f"Nothing released. Consent form for {data.RELEASE_TARGET} sent to the member"
    elif kind == "account":
        existing = data.ACCOUNTS.get(values["email"].strip().lower())
        if values["decision"] == "Create a new account":
            if existing:
                raise Refused(f"Blocked: an account already exists for that email ({existing}). "
                              "A second one would split the chart.")
            raise Refused("Search did not match the email in this message")
        if not existing:
            raise Refused("No account uses that email")
        outcome = f"Existing account found; sign-in link sent. No second account created ({existing})"
    else:
        if values["decision"] != "Warm transfer to on-call clinician":
            raise Refused("Blocked: transfer to the on-call clinician comes first")
        status, nxt = "Escalated", "On-call clinician owns follow-up; confirm at shift handoff"
        outcome = "Stayed on the line and warm transferred the caller to the on-call clinician"
    c.update(status=status, outcome=outcome, next=nxt, ref=f"R-{cid[2:]}")
    return outcome


def view(desk: dict, cid: str) -> dict:
    c = contact(desk, cid)
    out = {k: c[k] for k in ("id", "channel", "who", "kind", "subject", "message", "verified", "status",
                             "outcome", "next", "ref", "draft", "signed")}
    m = desk["members"][c["member"]]
    out["guidance"] = data.GUIDANCE[c["kind"]]
    out["fields"] = data.FIELDS[c["kind"]]
    out["name"] = m["name"]
    out["chart"] = {k: m[k] for k in ("appointments", "medications", "consents", "notes")} if c["verified"] else None
    out["hint"] = ([data.PROVIDER_CODES[cid], m["dob"]] if c["who"] == "provider" else [m["dob"], m["zip"]])
    return out
