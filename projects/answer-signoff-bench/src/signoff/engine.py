"""Question -> plan -> answer. No model: the same question, role and definitions give the same answer,
and a word the engine does not know stops it instead of being guessed at."""

from __future__ import annotations

import re

from .data import ACCOUNTS, INVOICES, MONTHS, REGIONS, TICKETS

# term -> choice id -> what the choice means
TERMS = {
    "revenue": {"net": "Invoiced minus refunds", "gross": "Invoiced, refunds ignored"},
    "active customer": {
        "billed": "Has an invoice in the last three months on file (Oct to Dec)",
        "crm": "Status field in the CRM says active",
    },
    "enterprise": {"seats": "500 seats or more", "crm": "Segment field in the CRM says Enterprise"},
}

ROLES = {
    "finance": "Finance lead: every region, money visible",
    "west_rep": "Sales rep, West: West accounts only, money visible",
    "support": "Support lead: every region, no money",
}

METRICS = ("revenue", "refunds", "active customers", "customers", "urgent tickets", "open tickets")
MONEY = ("revenue", "refunds")
GROUPS = ("region", "segment", "owner", "account")
PERIODS = {
    "q3": MONTHS[0:3], "q4": MONTHS[3:6], "july": MONTHS[0:1], "august": MONTHS[1:2], "september": MONTHS[2:3],
    "october": MONTHS[3:4], "november": MONTHS[4:5], "december": MONTHS[5:6],
}
_FILLER = set(
    "a an the of in for by per what which who how many much is are was were do does we have has our show me list "
    "give total count number did get from to and with there top per each all accounts account tickets".split()  # noqa: SIM905
)


class Question:
    def __init__(self, text: str):
        rest = " " + " ".join(re.findall(r"[a-z0-9]+", text.lower())) + " "

        def take(phrase: str) -> bool:
            nonlocal rest
            found = f" {phrase} " in rest
            rest = rest.replace(f" {phrase} ", " ")
            return found

        top = re.search(r" top (\d{1,2}) ", rest)
        self.top = int(top.group(1)) if top else None
        if top:
            rest = rest.replace(top.group(0), " ")
        self.group = next((g for g in GROUPS if take(f"by {g}") or take(f"per {g}") or take(f"each {g}")), None)
        if self.top and not self.group:
            self.group = "account"
        found = []
        for m in METRICS:
            singular = m[:-1] if m.endswith("s") else m
            if take(m) | take(singular):
                found.append(m)
        self.metric = found[0] if len(found) == 1 else None
        self.metrics_found = found
        self.enterprise = take("enterprise")
        self.regions = [r for r in REGIONS if take(r.lower())]
        self.periods = [p for p in PERIODS if take(p)]
        take("region")
        self.unknown = [w for w in rest.split() if w not in _FILLER]


def _refuse(message: str, plan: list | None = None) -> dict:
    return {"status": "refused", "message": message, "plan": plan or []}


def ask(question: str, role: str, definitions: dict[str, str]) -> dict:
    q = Question(question)
    if q.unknown:
        return _refuse(f"I do not know what “{' '.join(q.unknown)}” means here, so I will not guess.")
    if len(q.metrics_found) > 1:
        return _refuse("Ask for one measure at a time: " + ", ".join(q.metrics_found) + ".")
    if not q.metric:
        return _refuse("I found no measure. I can count revenue, refunds, customers, active customers, "
                       "open tickets and urgent tickets.")
    if len(q.periods) > 1:
        return _refuse("Ask for one period at a time.")
    if role == "support" and (q.metric in MONEY or q.top and q.metric not in ("open tickets", "urgent tickets")):
        return _refuse("Your role does not see money, so this is not answered and nothing is read from billing.",
                       [{"source": "access rule", "text": "Support lead: billing is closed", "rows": 0}])
    if role == "west_rep" and any(r != "West" for r in q.regions):
        return _refuse("Your role sees West accounts only.",
                       [{"source": "access rule", "text": "Sales rep: region = West", "rows": 0}])

    needed = [t for t, hit in (("revenue", q.metric == "revenue"),
                               ("active customer", q.metric == "active customers"),
                               ("enterprise", q.enterprise)) if hit]
    missing = [t for t in needed if definitions.get(t) not in TERMS[t]]
    if missing:
        return {"status": "needs_definition", "missing": missing, "plan": [],
                "message": "Two readings give two answers. Say what you mean by " + " and ".join(missing) + "."}

    plan = []

    def step(source: str, text: str, rows: list) -> None:
        plan.append({"source": source, "text": text, "rows": len(rows)})

    accounts = list(ACCOUNTS)
    step("CRM", "Read accounts", accounts)
    if role == "west_rep":
        accounts = [a for a in accounts if a["region"] == "West"]
        step("access rule", "Keep West only, before anything is counted", accounts)
    if q.regions:
        accounts = [a for a in accounts if a["region"] in q.regions]
        step("CRM", "Keep region " + " or ".join(q.regions), accounts)
    if q.enterprise:
        if definitions["enterprise"] == "seats":
            accounts = [a for a in accounts if a["seats"] >= 500]
        else:
            accounts = [a for a in accounts if a["segment"] == "Enterprise"]
        step("CRM", "Enterprise: " + TERMS["enterprise"][definitions["enterprise"]], accounts)
    ids = {a["id"] for a in accounts}
    months = PERIODS[q.periods[0]] if q.periods else MONTHS

    if q.metric in MONEY:
        records = [i for i in INVOICES if i["account"] in ids and i["month"] in months]
        step("Billing", f"Read invoices {months[0]} to {months[-1]}", records)
        if q.metric == "refunds":
            records = [i for i in records if i["refunded"]]
            step("Billing", "Keep refunded invoices", records)
            value_of = lambda i: i["refunded"]  # noqa: E731
        else:
            net = definitions["revenue"] == "net"
            step("glossary", "Revenue: " + TERMS["revenue"][definitions["revenue"]], records)
            value_of = lambda i: i["amount"] - (i["refunded"] if net else 0)  # noqa: E731
        account_of = lambda i: i["account"]  # noqa: E731
    elif q.metric.endswith("tickets"):
        records = [t for t in TICKETS if t["account"] in ids and t["month"] in months]
        step("Support", "Read open tickets", records)
        if q.metric == "urgent tickets":
            records = [t for t in records if t["priority"] == "urgent"]
            step("Support", "Keep urgent", records)
        value_of = lambda t: 1  # noqa: E731
        account_of = lambda t: t["account"]  # noqa: E731
    else:
        if q.metric == "active customers":
            if definitions["active customer"] == "crm":
                accounts = [a for a in accounts if a["status"] == "active"]
                step("CRM", "Active: " + TERMS["active customer"]["crm"], accounts)
            else:
                billed = {i["account"] for i in INVOICES if i["month"] in MONTHS[3:]}
                accounts = [a for a in accounts if a["id"] in billed]
                step("Billing", "Active: " + TERMS["active customer"]["billed"], accounts)
        records = accounts
        value_of = lambda a: 1  # noqa: E731
        account_of = lambda a: a["id"]  # noqa: E731

    by_id = {a["id"]: a for a in accounts}
    result = {"status": "answered", "metric": q.metric, "money": q.metric in MONEY, "plan": plan,
              "value": sum(value_of(r) for r in records), "records": records, "table": []}
    if q.group:
        sums: dict[str, int] = {}
        for r in records:
            a = by_id[account_of(r)]
            key = a["name"] if q.group == "account" else a[q.group]
            sums[key] = sums.get(key, 0) + value_of(r)
        rows = sorted(sums.items(), key=lambda kv: (-kv[1], kv[0]))[: q.top]
        result["table"] = [{"name": k, "value": v} for k, v in rows]
        if q.top:
            result["value"] = sum(v for _, v in rows)
    return result
