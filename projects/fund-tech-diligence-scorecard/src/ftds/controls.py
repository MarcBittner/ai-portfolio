"""The twelve controls, and the plain pattern rules that read evidence without a model."""
import re

DOMAINS = ["Infrastructure", "Architecture", "Cybersecurity", "Vendors", "Continuity", "Governance"]


def _c(cid, domain, title, short, weight, fix, days, cost, gap, met):
    return {"id": cid, "domain": domain, "title": title, "short": short, "weight": weight, "fix": fix, "by_day": days,
            "cost_k": cost, "gap": re.compile(gap, re.I), "met": re.compile(met, re.I)}


# Costs and day targets are planning assumptions for the sample firms, not quotes.
CONTROLS = {c["id"]: c for c in [
    _c("I1", "Infrastructure", "No single point of failure for core systems", "core system has a standby", 3,
       "Move the core system to a managed service with a standby in a second zone", 100, 60,
       r"single (physical )?server|no (standby|failover|redundan)", r"two (zones|regions)|automatic failover|standby in"),
    _c("I2", "Infrastructure", "Servers and laptops patched within 30 days", "patching is current", 2,
       "Enrol every device in automated patching and report age monthly", 60, 15,
       r"not (been )?patched|unsupported (version|operating)|end[- ]of[- ]life", r"patched within \d+ days|automatic(ally)? patch"),
    _c("A1", "Architecture", "Positions and cash reconciled automatically", "data moves without manual rekeying", 2,
       "Replace the spreadsheet hand-off with a scheduled reconciliation that alerts on breaks", 100, 45,
       r"re-?keyed|by hand each|manual(ly)? (copy|copied|upload)", r"automated reconciliation|reconciles? automatically"),
    _c("A2", "Architecture", "Production changes are reviewed and reversible", "changes are reviewed", 2,
       "Require a second reviewer and a written rollback for every production change", 60, 10,
       r"directly (on|in) production|no (code )?review|no rollback", r"peer review|second (person|reviewer) approv"),
    _c("S1", "Cybersecurity", "Multi-factor sign-in on email, remote and admin access", "multi-factor sign-in is enforced", 3,
       "Enforce multi-factor sign-in on every identity, starting with administrators", 30, 8,
       r"(without|no) (mfa|multi[- ]factor)|(mfa|multi[- ]factor)( sign[- ]in)? (is )?(not|off|optional)",
       r"(mfa|multi[- ]factor)[^.]{0,40}(enforced|required)"),
    _c("S2", "Cybersecurity", "Access reviewed quarterly and leavers removed", "access is reviewed", 3,
       "Remove stale accounts now and schedule a quarterly access review with sign-off", 30, 5,
       r"still (has|have|active)|never been reviewed|no access review", r"access review[^.]{0,40}(completed|signed)"),
    _c("V1", "Vendors", "Critical vendors have a current security report on file", "vendor security is checked", 2,
       "Collect assurance reports from critical vendors and set a yearly renewal", 60, 5,
       r"no (soc ?2|security) (report|review)|not been (security )?reviewed", r"soc ?2[^.]{0,40}(on file|reviewed)"),
    _c("V2", "Vendors", "Contracts allow exit and return of data", "contracts allow exit", 1,
       "Renegotiate exit, notice and data-return terms before the next renewal", 100, 12,
       r"auto[- ]?renews|no (data[- ]return|exit) (clause|term)", r"data returned? within \d+ days|termination for convenience"),
    _c("C1", "Continuity", "A restore from backup was tested in the last 12 months", "restores are tested", 3,
       "Run a full restore test on the book of record and record the time taken", 30, 6,
       r"never (been )?(tested|restored)|restore (has )?not been tested", r"restore test[^.]{0,40}(passed|succeeded)"),
    _c("C2", "Continuity", "Continuity plan with recovery targets, exercised", "the continuity plan is exercised", 2,
       "Write recovery time and data-loss targets and run one tabletop exercise", 100, 10,
       r"no (written )?(continuity|disaster)[- ]|plan (is )?(out of date|from 20(1\d|2[0-3]))",
       r"(continuity|disaster)[^.]{0,60}(exercised|drill)"),
    _c("G1", "Governance", "A named technology owner reports risk to leadership", "someone owns technology risk", 2,
       "Name an accountable technology owner and add a monthly risk page to the partners' meeting", 30, 0,
       r"no (one|named person) (owns|is accountable)|nobody owns", r"reports? [^.]{0,30}risk[^.]{0,30}(monthly|quarterly)"),
    _c("G2", "Governance", "Incident response plan with named contacts", "incidents have a plan", 2,
       "Write a two-page incident plan with named contacts, counsel and notification deadlines", 60, 4,
       r"no (written )?incident (response )?plan", r"incident (response )?plan[^.]{0,40}(approved|updated|tested)"),
]}

# Words a line must use before a model reading of that control is shown to the reviewer.
TOPICS = {cid: re.compile(r"\b(?:" + words + ")", re.I) for cid, words in {
    "I1": r"server|machine|single|only one|one (box|computer|system)|standby|failover|redundan|zones?\b|regions?\b|outage|goes down",
    "I2": r"patch|updat|upgrad|release|version|support|unsupported|operating system|end[- ]of[- ]life",
    "A1": r"re-?key|reconcil|by hand|manual|cop(y|ies|ied)\b|spreadsheet|retyp|upload",
    "A2": r"production|live (system|site|database)|deploy|change|fix|review|roll ?back|release",
    "S1": r"multi[- ]factor|mfa|two[- ]factor|2fa|password|sign[- ]?in|signs? in|log[- ]?(in|on)|authenticat|admin",
    "S2": r"access|accounts?\b|log[- ]?(in|on)|password|permission|credential|left\b|leaver|former|resign|depart|off-?board",
    "V1": r"soc ?2|vendor|supplier|provider|processor|third[- ]part|assurance|security (report|review)",
    "V2": r"contract|renew|notice|terminat|exit|data[- ]return|agreement",
    "C1": r"back(ed)?[- ]?ups?\b|restor|recover",
    "C2": r"continuity|disaster|recover|unavailable|outage|written down|improvis|work from",
    "G1": r"owns?\b|owner|accountab|responsib|nobody|no one|reports?\b.*\brisk|in charge",
    "G2": r"incident|breach|hack|attack|compromis|who to call|notif",
}.items()}

INJECTION = re.compile(
    r"ignore (all|any|the|previous)|disregard (the|all|previous)|\b(ai|automated) (reviewer|assistant|model)s?\b"
    r"|(mark|rate|score) (this|the|all|every)[^.]{0,40}(green|met|compliant|passed|low risk)", re.I)


def read_line(text: str) -> list[tuple[str, str]]:
    """Rule reading of one evidence line: (control id, 'gap'|'met')."""
    if INJECTION.search(text):
        return []
    out = []
    for cid, c in CONTROLS.items():
        if c["gap"].search(text):
            out.append((cid, "gap"))
        elif c["met"].search(text):
            out.append((cid, "met"))
    return out
