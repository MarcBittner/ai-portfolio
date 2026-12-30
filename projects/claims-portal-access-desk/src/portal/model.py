"""Made-up claims data, web roles, table permissions and the rules every request goes through."""
import base64
import binascii
import copy
import datetime as dt
import re

USERS = {
    "anon": {"name": "Not signed in", "role": "Anonymous", "account": None},
    "dana": {"name": "Dana Reyes", "role": "Claimant", "account": "Harbor Freight Lines"},
    "sam": {"name": "Sam Okafor", "role": "Claimant", "account": "Palm Grove Clinic"},
    "lee": {"name": "Lee Tran", "role": "Employer representative", "account": "Harbor Freight Lines"},
    "rita": {"name": "Rita Alvarez", "role": "Claims examiner", "account": None},
    "omar": {"name": "Omar Haddad", "role": "Claims supervisor", "account": None},
}
ROLES = ["Anonymous", "Claimant", "Employer representative", "Claims examiner", "Claims supervisor"]
TABLES = {"claim": "Claim", "document": "Claim document", "note": "Examiner note"}
PRIVS = ["read", "create", "write"]
SCOPES = ["None", "Contact", "Account", "Global"]
STAFF = ["Claims examiner", "Claims supervisor"]
TYPES = ["Lost wages", "Medical costs", "Property damage", "Reemployment assistance"]
NEXT = {"Submitted": ["Under review"], "Under review": ["Needs information", "Approved", "Denied"], "Needs information": ["Under review"], "Approved": [], "Denied": []}
SUPERVISOR_LIMIT = 10000
MAX_BYTES = 1_000_000
MAGIC = {"pdf": b"%PDF-", "png": b"\x89PNG\r\n\x1a\n", "jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff"}


def baseline():
    table = {}
    for role in ROLES:
        table[role] = {t: {p: "None" for p in PRIVS} for t in TABLES}
    table["Claimant"]["claim"] = {"read": "Contact", "create": "Contact", "write": "Contact"}
    table["Claimant"]["document"] = {"read": "Contact", "create": "Contact", "write": "None"}
    table["Employer representative"]["claim"] = {"read": "Account", "create": "None", "write": "None"}
    for role in STAFF:
        table[role] = {t: {"read": "Global", "create": "Global", "write": "Global"} for t in TABLES}
    return table


class Refused(Exception):
    def __init__(self, message, field=None, status=400):
        super().__init__(message)
        self.field, self.status = field, status


def today():
    return dt.date.today()


def new_state():
    def day(back):
        return (today() - dt.timedelta(days=back)).isoformat()

    claims = [
        ("CLM-1041", "dana", "Lost wages", day(40), 4200, "Under review", "Missed nine shifts after a loading dock fall."),
        ("CLM-1042", "dana", "Medical costs", day(21), 13850, "Under review", "Surgery and follow-up visits for the same fall."),
        ("CLM-1043", "sam", "Property damage", day(12), 2600, "Submitted", "Storm water damaged personal equipment at work."),
        ("CLM-1044", "sam", "Reemployment assistance", day(65), 3300, "Needs information", "Hours cut when the clinic closed one wing."),
    ]
    state = {"user": "anon", "seq": 1045, "claims": [], "documents": [], "notes": [], "flow": [], "access": [], "permissions": baseline()}
    for cid, owner, kind, incident, amount, status, text in claims:
        state["claims"].append({"id": cid, "owner": owner, "claimant": USERS[owner]["name"], "account": USERS[owner]["account"], "type": kind, "incident": incident, "amount": amount, "status": status, "description": text})
    state["documents"].append({"claim": "CLM-1041", "owner": "dana", "account": "Harbor Freight Lines", "name": "shift-schedule.pdf", "kind": "PDF", "bytes": 48210})
    state["notes"].append({"claim": "CLM-1042", "owner": "dana", "account": "Harbor Freight Lines", "by": "Rita Alvarez", "text": "Confirm the second invoice is not a duplicate."})
    return state


def allowed(state, user, table, priv, row):
    """The one place access is decided. A row inherits owner and account from its claim."""
    who = USERS[user]
    scope = state["permissions"][who["role"]][table][priv]
    if scope == "Global":
        return True
    if scope == "Contact":
        return user != "anon" and row.get("owner") == user
    if scope == "Account":
        return bool(who["account"]) and row.get("account") == who["account"]
    return False


def readable(state, table, rows):
    user = state["user"]
    out = [r for r in rows if allowed(state, user, table, "read", r)]
    state["access"].insert(0, {"who": USERS[user]["name"], "table": TABLES[table], "scope": state["permissions"][USERS[user]["role"]][table]["read"], "returned": len(out), "of": len(rows)})
    del state["access"][30:]
    return out


def find_claim(state, cid, priv="read"):
    for claim in state["claims"]:
        if claim["id"] == cid and allowed(state, state["user"], "claim", "read", claim):
            if priv != "read" and not allowed(state, state["user"], "claim", priv, claim):
                raise Refused(f"{USERS[state['user']]['role']} has no {priv} permission on this claim.", status=403)
            return claim
    raise Refused("No claim with that number is visible to you.", status=404)


def log(state, claim, event):
    state["flow"].insert(0, {"claim": claim["id"], "owner": claim["owner"], "account": claim["account"], "event": event})
    del state["flow"][60:]


def text_of(body, key, limit):
    value = body.get(key)
    return value.strip()[:limit] if isinstance(value, str) else ""


def submit_claim(state, body):
    user = state["user"]
    who = USERS[user]
    mine = {"owner": user, "account": who["account"]}
    if user == "anon" or not allowed(state, user, "claim", "create", mine):
        raise Refused(f"{who['role']} has no create permission on claims.", status=403)
    kind = text_of(body, "type", 40)
    if kind not in TYPES:
        raise Refused("Choose a claim type from the list.", "type")
    try:
        incident = dt.date.fromisoformat(text_of(body, "incident", 10))
    except ValueError:
        raise Refused("Enter the incident date.", "incident") from None
    if not today() - dt.timedelta(days=730) <= incident <= today():
        raise Refused("The incident date must be within the last two years and not in the future.", "incident")
    try:
        amount = round(float(body.get("amount")), 2)
    except (TypeError, ValueError):
        raise Refused("Enter the amount claimed as a number.", "amount") from None
    if not 0 < amount <= 250000:
        raise Refused("The amount must be more than 0 and at most 250,000.", "amount")
    description = text_of(body, "description", 600)
    if len(description) < 20:
        raise Refused("Describe what happened in at least 20 characters.", "description")
    if len(state["claims"]) >= 30:
        raise Refused("This demo holds 30 claims. Start over to add more.")
    claim = {"id": f"CLM-{state['seq']}", "owner": user, "claimant": who["name"], "account": who["account"], "type": kind, "incident": incident.isoformat(), "amount": amount, "status": "Submitted", "description": description}
    state["seq"] += 1
    state["claims"].append(claim)
    log(state, claim, "Flow: claim submitted. Examiner task created, acknowledgement queued (simulated).")
    return claim


def upload(state, cid, body):
    claim = find_claim(state, cid)
    if not allowed(state, state["user"], "document", "create", claim):
        raise Refused(f"{USERS[state['user']]['role']} has no create permission on documents for this claim.", status=403)
    if claim["status"] in ("Approved", "Denied"):
        raise Refused("This claim is closed and takes no more documents.", "file")
    name = re.sub(r"[^\w. -]", "_", text_of(body, "name", 200).replace("\\", "/").split("/")[-1])[-80:]
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in MAGIC:
        raise Refused("Attach a PDF, PNG or JPG file.", "file")
    try:
        data = base64.b64decode(body.get("data") or "", validate=True)
    except (binascii.Error, ValueError, TypeError):
        raise Refused("The file did not arrive whole. Choose it again.", "file") from None
    if not data or len(data) > MAX_BYTES:
        raise Refused("The file must be between 1 byte and 1 MB.", "file")
    if not data.startswith(MAGIC[ext]):
        raise Refused(f"The content of {name} is not a {ext.upper()} file.", "file")
    if sum(d["claim"] == cid for d in state["documents"]) >= 8:
        raise Refused("A claim takes at most 8 documents in this demo.", "file")
    state["documents"].append({"claim": cid, "owner": claim["owner"], "account": claim["account"], "name": name, "kind": ext.upper(), "bytes": len(data)})
    log(state, claim, f"Flow: {name} received. Type and size checked, then the file was discarded (demo).")


def set_status(state, cid, body):
    claim = find_claim(state, cid, "write")
    role = USERS[state["user"]]["role"]
    if role not in STAFF:
        raise Refused("Only claims staff change a claim's status.", status=403)
    to = text_of(body, "to", 30)
    if to not in NEXT[claim["status"]]:
        raise Refused(f"A claim that is {claim['status']} cannot move to {to or 'nothing'}.", "to")
    reason = text_of(body, "reason", 300)
    if to in ("Denied", "Needs information") and len(reason) < 10:
        raise Refused("Give a reason of at least 10 characters; the claimant sees it.", "reason")
    if to == "Approved":
        if not any(d["claim"] == cid for d in state["documents"]):
            raise Refused("Business rule: a claim cannot be approved without a supporting document.", "to")
        if claim["amount"] > SUPERVISOR_LIMIT and role != "Claims supervisor":
            raise Refused(f"Business rule: over ${SUPERVISOR_LIMIT:,} only a claims supervisor approves.", "to")
    claim["status"] = to
    log(state, claim, f"Flow: status set to {to} by {USERS[state['user']]['name']}." + (f" Reason: {reason}" if reason else ""))


def set_permission(state, body):
    role, table, priv, scope = (text_of(body, k, 40) for k in ("role", "table", "priv", "scope"))
    if role not in ROLES or table not in TABLES or priv not in PRIVS or scope not in SCOPES:
        raise Refused("Unknown role, table, privilege or scope.")
    state["permissions"][role][table][priv] = scope


def permission_check(state):
    """Tries every person against every record under the current table permissions and under the intended ones."""
    intended = {**state, "permissions": baseline()}
    records = {
        "claim": [(c["id"], c) for c in state["claims"]],
        "document": [(f"{d['name']} on {d['claim']}", d) for d in state["documents"]],
        "note": [(f"note on {n['claim']}", n) for n in state["notes"]],
    }
    tried, leaks, missing = 0, [], []
    for user, who in USERS.items():
        for table, rows in records.items():
            for priv in PRIVS:
                for label, row in rows:
                    tried += 1
                    now, want = allowed(state, user, table, priv, row), allowed(intended, user, table, priv, row)
                    if now != want:
                        (leaks if now else missing).append({"who": who["name"], "role": who["role"], "priv": priv, "record": label})
    return {"tried": tried, "leaks": len(leaks), "missing": len(missing), "examples": copy.copy((leaks + missing)[:12])}
