from __future__ import annotations

import re

from . import seed


class Refused(Exception):
    pass


# First match wins, so the dangerous cases stand first.
RULES = [
    ("Account takeover", "P1", r"phish|typed my password|clicked (a|the|that) link|hacked|suspicious (login|sign)|gift cards?|mfa prompts?",
     ["Reset the password and end every session", "Check mail forwarding rules and recent sign-ins", "Warn the team if the mail went wider"]),
    ("Lost device", "P1", r"stolen|lost (my )?(laptop|phone|computer)",
     ["Lock or wipe it in MDM", "End sessions and reset the password", "Record what data was on it"]),
    ("System outage", "P2", r"(shopify|checkout|slack|email|internet|wi-?fi|network|3pl|warehouse system).*(down|not load|will not load|outage|nobody|whole team|everyone)",
     ["Check the vendor status page", "Post in the team channel with the next update time", "Open a ticket with the vendor"]),
    ("Onboarding", "P3", r"new (hire|starter|employee)|starts? (on )?(monday|next week|tomorrow)",
     ["Create the accounts for the role", "Enroll the laptop in MDM", "Book the first-day walkthrough"]),
    ("Access request", "P3", r"access|permission|license|\bseat\b|invite",
     ["Ask the app's owner to approve", "Give the lowest role that does the job", "Add it to the next access review"]),
    ("Office and hardware", "P4", r"printer|monitor|keyboard|wi-?fi|conference|projector|cable|laptop",
     ["Restart the device and check cables", "Check it against the asset list", "Order a part if it is broken"]),
    ("How-to", "P4", r"",
     ["Answer with the knowledge base article", "Write one if it is missing"]),
]
SLA_HOURS = {"P1": 1, "P2": 4, "P3": 24, "P4": 72}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]*\w")
CARD = re.compile(r"\b\d(?:[ -]?\d){12,18}\b")
SECRET = re.compile(r"(password|passcode|api key|token)(\s*(?:is\b|:|=)\s*)(\S+)", re.I)


def _luhn(number: str) -> bool:
    digits = [int(c) for c in number if c.isdigit()][::-1]
    return (sum(digits[0::2]) + sum(sum(divmod(d * 2, 10)) for d in digits[1::2])) % 10 == 0


def redact(text: str) -> tuple[str, list[str]]:
    """The text that may be pasted into an AI tool, and what was taken out."""
    found = []

    def card(m: re.Match) -> str:
        if not _luhn(m.group()):
            return m.group()
        found.append("card number")
        return "[card number]"

    text = CARD.sub(card, text)
    text, emails = EMAIL.subn("[email address]", text)
    text, secrets = SECRET.subn(r"\1\2[password]", text)
    found = found[:1] + ["email address"] * bool(emails) + ["password"] * bool(secrets)
    return text, found


def triage(text: str) -> tuple[str, str, list[str]]:
    return next((c, p, steps) for c, p, pattern, steps in RULES if re.search(pattern, text, re.I | re.S))


class Desk:
    def __init__(self) -> None:
        self.people = {p[0]: {"id": p[0], "name": p[1], "team": p[2], "status": p[3]} for p in seed.PEOPLE}
        self.accounts = {
            a[0]: {"id": a[0], "person": a[1], "app": a[2], "role": a[3], "mfa": a[4], "idle_days": a[5],
                   "approved": a[6], "active": True, "decision": None, "note": ""}
            for a in seed.ACCOUNTS
        }
        self.tickets: list[dict] = []
        for text, hours, closed in seed.TICKETS:
            self.add_ticket(text, hours, closed)

    def leaving(self, account: dict) -> bool:
        return self.people[account["person"]]["status"] == "leaving"

    def flags(self, a: dict) -> list[str]:
        if not a["active"]:
            return []
        out = []
        if self.leaving(a):
            out.append("Leaver")
        if not a["mfa"]:
            out.append("No MFA")
        if a["role"] == "Admin" and not a["approved"]:
            out.append("Admin with no approval")
        if a["role"] == "Shared login":
            out.append("Shared login")
        if a["idle_days"] > 60:
            out.append(f"Unused {a['idle_days']} days")
        return out

    def decide(self, account_id: str, decision: str, note: str = "") -> None:
        a = self.accounts[account_id]
        note = note.strip()
        if not a["active"]:
            raise Refused("This account is already removed.")
        if decision == "keep":
            if self.leaving(a):
                raise Refused("This person is leaving, so the account cannot be kept.")
            if self.flags(a) and not note:
                raise Refused("This account is flagged. Write why it stays.")
        elif a["app"] in seed.MANUAL_APPS and not note:
            raise Refused(f"{a['app']}: {seed.MANUAL_APPS[a['app']]}. Do that, then write what you did.")
        a["decision"], a["note"] = decision, note
        a["active"] = decision != "remove"

    def offboard(self, person_id: str) -> list[dict]:
        if self.people[person_id]["status"] != "leaving":
            raise Refused("This person is not marked as leaving.")
        mine = sorted((a for a in self.accounts.values() if a["person"] == person_id and a["active"]),
                      key=lambda a: a["app"] != "Google Workspace")
        if not mine:
            raise Refused("Nothing is left to close for this person.")
        steps = []
        for a in mine:
            manual = seed.MANUAL_APPS.get(a["app"])
            if manual:
                steps.append({"text": f"{a['app']}: {manual}. Then remove it in the access review.", "done": False})
            else:
                self.decide(a["id"], "remove")
                steps.append({"text": f"{a['app']}: account closed", "done": True})
        return steps

    def add_ticket(self, text: str, hours: int = 0, closed: bool = False) -> dict:
        clean, found = redact(text)
        category, priority, steps = triage(text)
        ticket = {"n": 101 + len(self.tickets), "text": clean, "removed": found, "category": category,
                  "priority": priority, "steps": steps, "due_hours": SLA_HOURS[priority], "age_hours": hours,
                  "closed": closed, "late": not closed and hours > SLA_HOURS[priority]}
        self.tickets.append(ticket)
        return ticket

    def licenses(self) -> list[dict]:
        return [{"app": app, "paid": paid, "used": used, "monthly": paid * price, "unused": (paid - used) * price}
                for app, (paid, used, price) in seed.LICENSES.items()]

    def summary(self) -> dict:
        active = [a for a in self.accounts.values() if a["active"]]
        return {
            "leaver_accounts": sum(self.leaving(a) for a in active),
            "flagged": sum(bool(self.flags(a)) for a in active),
            "late_tickets": sum(t["late"] for t in self.tickets),
            "unused_dollars": sum(row["unused"] for row in self.licenses()),
        }

    def report(self) -> str:
        s = self.summary()
        total, enrolled, patched = seed.DEVICES
        active = [a for a in self.accounts.values() if a["active"]]
        by_priority = ", ".join(f"{p} {sum(t['priority'] == p for t in self.tickets)}" for p in SLA_HOURS)
        spend = sum(row["monthly"] for row in self.licenses())
        paid, used, _ = seed.LICENSES["Claude"]
        return "\n".join([
            "IT monthly report (invented data)",
            "",
            f"Tickets: {len(self.tickets)} ({by_priority}); {sum(not t['closed'] for t in self.tickets)} open, {s['late_tickets']} past SLA",
            f"Leaver accounts still on: {s['leaver_accounts']}",
            f"Accounts without MFA: {sum(not a['mfa'] for a in active)}",
            f"Admins with no approval: {sum('Admin with no approval' in self.flags(a) for a in active)}",
            f"Devices: {enrolled} of {total} in MDM, {patched} of {total} patched",
            f"Software spend: ${spend:,} a month, ${s['unused_dollars']:,} of it on unused seats",
            f"AI: Claude {used} of {paid} seats in use; tickets with private data taken out: {sum(bool(t['removed']) for t in self.tickets)}",
            "",
            "Recommendation: " + (
                "finish offboarding today." if s["leaver_accounts"] else
                "close the MFA gaps and unapproved admin roles next." if s["flagged"] else
                "cut the unused seats at the next renewal."),
        ])
