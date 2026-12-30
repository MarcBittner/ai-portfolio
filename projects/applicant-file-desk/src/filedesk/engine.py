"""Reads applicant documents, checks them against each other, never declines: anything unconfirmed goes to a person."""
import re
from datetime import date, datetime, timedelta

AS_OF = date(2026, 12, 15)
PERIODS = {"weekly": 52, "biweekly": 26, "bi-weekly": 26, "every two weeks": 26, "semimonthly": 24, "semi-monthly": 24, "twice a month": 24, "monthly": 12}
CHECKS = {
    "readable": "Every document is recognised and its key figures are read",
    "name": "Every document names the applicant",
    "stub_math": "Gross minus deductions equals net on each pay stub",
    "deposit": "Each net pay, benefit and gig payout appears as a bank deposit",
    "ytd": "Year-to-date totals agree with the pay periods",
    "balance": "Bank statement lines add up to the closing balance",
    "recent": "The newest pay stub is at most 45 days old",
    "offer": "An offer letter alone is not counted as income",
}
AMOUNT = re.compile(r"(?<![\d.,])\$?\s?(\d{1,3}(?:,\d{3})+\.\d{2}|\d+\.\d{2})(?![\d]|[.,]\d)")
DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}, \d{4})\b")
TXN = re.compile(r"^\s*(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})\s+(.+?)\s+([+-])\s?\$?([\d,]+\.\d{2})\s*$")


def cents(s: str) -> int:
    return round(float(s.replace(",", "")) * 100)


def money(c: int) -> str:
    return f"${c / 100:,.2f}"


def to_date(s: str) -> date | None:
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def amount(lines, label, not_before=r"(ytd|year[ -]to[ -]date)\W*$", not_after=r"^\W*(ytd|year)"):
    """First amount that follows the label on its own line, with the line as the quote."""
    for line in lines:
        for m in re.finditer(label, line, re.I):
            if (not_before and re.search(not_before, line[: m.start()], re.I)) or (not_after and re.search(not_after, line[m.end() :], re.I)):
                continue
            a = AMOUNT.match(line[m.end() :].lstrip(" :.\t=-"))
            if a:
                return {"value": cents(a.group(1)), "quote": line.strip()}
    return None


def text_after(lines, label):
    for line in lines:
        m = re.search(rf"(?:{label})\s*:\s*(.+?)(?:\s{{2,}}|$)", line, re.I)
        if m:
            return {"value": m.group(1).strip(), "quote": line.strip()}
    return None


def dated(lines, label):
    for line in lines:
        m = re.search(label, line, re.I)
        d = m and DATE.search(line[m.end() :])
        if d and to_date(d.group(1)):
            return {"value": to_date(d.group(1)).isoformat(), "quote": line.strip()}
    return None


def classify(text: str) -> str:
    t = text.lower()
    if "opening balance" in t:
        return "bank statement"
    if "payout statement" in t:
        return "gig payout statement"
    if "monthly benefit" in t:
        return "benefits letter"
    if "offer" in t and ("annual salary" in t or "base salary" in t):
        return "offer letter"
    if re.search(r"pay date|net pay|check date|paid on|take[- ]home|salary slip|earnings statement", t):
        return "pay stub"
    return "unrecognised"


def read(text: str) -> dict:
    lines = text.splitlines()
    kind = classify(text)
    f, rows = {}, []
    if kind == "pay stub":
        f["name"] = text_after(lines, "employee name|employee|paid to")
        f["employer"] = text_after(lines, "employer|company")
        f["pay_date"] = dated(lines, "pay date|paid on|check date")
        f["gross"] = amount(lines, r"gross (?:pay|earnings)|total earnings|\bgross\b")
        f["deductions"] = amount(lines, r"total deductions|taxes and deductions|withholdings|\bdeductions\b")
        f["net"] = amount(lines, r"net pay|take[- ]home(?: pay)?|amount deposited|\bnet\b")
        f["ytd"] = amount(lines, r"ytd gross|gross ytd|year[ -]to[ -]date (?:gross|earnings)|ytd earnings", None, None)
        freq = next((w for w in sorted(PERIODS, key=len, reverse=True) if re.search(rf"(?<![\w-]){w}\b", text, re.I)), None)
        f["frequency"] = freq and {"value": freq, "quote": next(x.strip() for x in lines if freq in x.lower())}
        need = ("name", "pay_date", "gross", "deductions", "net", "frequency")
    elif kind == "bank statement":
        f["name"] = text_after(lines, "account holder|customer|name")
        f["opening"] = amount(lines, "opening balance", None, None)
        f["closing"] = amount(lines, "closing balance", None, None)
        for line in lines:
            m = TXN.match(line)
            if m and to_date(m.group(1)):
                rows.append({"date": to_date(m.group(1)).isoformat(), "what": m.group(2), "value": cents(m.group(4)) * (1 if m.group(3) == "+" else -1), "quote": line.strip()})
        need = ("name", "opening", "closing")
    elif kind == "benefits letter":
        f["name"] = text_after(lines, "recipient|beneficiary|name")
        f["monthly"] = amount(lines, r"monthly benefit(?: amount)?(?: is| of)?", None, None)
        need = ("name", "monthly")
    elif kind == "gig payout statement":
        f["name"] = text_after(lines, "driver|courier|worker|name")
        f["platform"] = text_after(lines, "platform")
        span = next((d for d in (DATE.findall(x) for x in lines if re.search("period", x, re.I)) if len(d) == 2), None)
        if span and to_date(span[0]) and to_date(span[1]):
            months = max(1, round(((to_date(span[1]) - to_date(span[0])).days + 1) / 30.44))
            f["months"] = {"value": months, "quote": " to ".join(span)}
        for line in lines:
            d, a = DATE.search(line), AMOUNT.findall(line)
            if d and a and re.search("payout", line, re.I) and to_date(d.group(1)):
                rows.append({"date": to_date(d.group(1)).isoformat(), "value": cents(a[-1]), "quote": line.strip()})
        need = ("name", "platform", "months")
    elif kind == "offer letter":
        f["name"] = text_after(lines, "candidate|dear|name")
        f["salary"] = amount(lines, r"(?:annual|base) salary(?: is| of)?", None, None)
        need = ("name", "salary")
    else:
        need = ()
    missing = [k for k in need if not f.get(k)]
    if kind == "gig payout statement" and not rows:
        missing.append("payout lines")
    return {"kind": kind, "fields": {k: v for k, v in f.items() if v}, "rows": rows, "missing": missing}


def same_person(a: str, b: str) -> bool:
    def parts(n):
        if "," in n:
            last, first = n.split(",", 1)
            n = f"{first} {last}"
        return [w for w in re.sub(r"[^\w\s]", " ", n.lower()).split() if len(w) > 1]

    x, y = parts(a), parts(b)
    return bool(x and y) and x[0] == y[0] and x[-1] == y[-1]


def check_file(applicant: str, texts: list[str], rent: float = 0, accepted: dict | None = None, off: set | None = None) -> dict:
    accepted, off = accepted or {}, off or set()
    docs = [read(t) for t in texts]
    findings = []

    def flag(check, doc, problem, ask, quote=""):
        if check not in off:
            fid = f"{check}:{doc + 1}:{sum(x['check'] == check and x['doc'] == doc + 1 for x in findings) + 1}"
            findings.append({"id": fid, "check": check, "doc": doc + 1, "problem": problem, "ask": ask, "quote": quote, "accepted": accepted.get(fid, "").strip()})

    for i, d in enumerate(docs):
        if d["kind"] == "unrecognised":
            flag("readable", i, "This document is not one of the five kinds the desk reads.", "Please send this document as a pay stub, bank statement, benefits letter, payout statement or offer letter.")
        elif d["missing"]:
            flag("readable", i, f"Not read from this {d['kind']}: {', '.join(d['missing'])}.", f"Please send a clearer copy of your {d['kind']}, as downloaded from the source.")
        n = d["fields"].get("name")
        if n and not same_person(applicant, n["value"]):
            flag("name", i, f"The {d['kind']} names {n['value']}, not {applicant}.", f"Please explain why your {d['kind']} is in the name of {n['value']}.", n["quote"])

    deposits = [r for d in docs if d["kind"] == "bank statement" for r in d["rows"] if r["value"] > 0]
    used = set()

    def deposit(value, when=None, days=5, name=""):
        for k, r in enumerate(deposits):
            near = when is None or abs((date.fromisoformat(r["date"]) - when).days) <= days
            if k not in used and r["value"] == value and near and name.lower() in r["what"].lower():
                used.add(k)
                return r
        return None

    for i, d in enumerate(docs):
        if d["kind"] != "bank statement" or d["missing"]:
            continue
        o, c = d["fields"]["opening"]["value"], d["fields"]["closing"]["value"]
        total = o + sum(r["value"] for r in d["rows"])
        if total != c:
            flag("balance", i, f"Opening balance plus the lines is {money(total)}, the statement says {money(c)}.", "Please download the bank statement again from your bank and send the full file.", d["fields"]["closing"]["quote"])

    sources, stubs = [], []
    for i, d in enumerate(docs):
        f = {k: v["value"] for k, v in d["fields"].items()}
        if d["kind"] == "pay stub" and not d["missing"]:
            pay, per = date.fromisoformat(f["pay_date"]), PERIODS[f["frequency"]]
            stubs.append((pay, i, f, per))
            if f["gross"] - f["deductions"] != f["net"]:
                flag("stub_math", i, f"{money(f['gross'])} minus {money(f['deductions'])} is not {money(f['net'])}.", "Please send the pay stub as issued by your payroll system.", d["fields"]["net"]["quote"])
            if not deposit(f["net"], pay):
                flag("deposit", i, f"No bank deposit of {money(f['net'])} within 5 days of {pay}.", f"Please send the statement that shows your pay of {pay}.", d["fields"]["net"]["quote"])
            if "ytd" in f:
                elapsed = pay.timetuple().tm_yday / (365 / per)
                if f["ytd"] < f["gross"] or f["ytd"] > f["gross"] * (elapsed + 1) * 1.15:
                    flag("ytd", i, f"Year to date {money(f['ytd'])} does not fit {money(f['gross'])} a period by {pay}.", "Please ask payroll for an earnings history for this year.", d["fields"]["ytd"]["quote"])
        elif d["kind"] == "benefits letter" and not d["missing"]:
            if deposit(f["monthly"]):
                sources.append({"kind": "benefit", "monthly": f["monthly"], "how": "monthly benefit, seen as a deposit", "doc": i + 1})
            else:
                flag("deposit", i, f"No bank deposit of {money(f['monthly'])} for this benefit.", "Please send a statement that shows the benefit being paid.", d["fields"]["monthly"]["quote"])
                if "deposit" in off:
                    sources.append({"kind": "benefit", "monthly": f["monthly"], "how": "from the letter only", "doc": i + 1})
        elif d["kind"] == "gig payout statement" and not d["missing"]:
            got = 0
            for r in d["rows"]:
                if deposit(r["value"], date.fromisoformat(r["date"]), 4, f["platform"].split()[0]) or "deposit" in off:
                    got += r["value"]
                else:
                    flag("deposit", i, f"Payout of {money(r['value'])} on {r['date']} is not in the bank statement.", f"Please send the statement that shows the {f['platform']} payout of {r['date']}.", r["quote"])
            if got:
                sources.append({"kind": "gig", "monthly": round(got / f["months"]), "how": f"payouts seen at the bank, averaged over {f['months']} months", "doc": i + 1})
        elif d["kind"] == "offer letter" and not d["missing"] and not stubs and not any(x["kind"] == "pay stub" for x in docs):
            flag("offer", i, f"Offered salary {money(f['salary'])} a year, no pay received yet.", "Please send your first pay stub, or confirm your start date so we can call the employer.", d["fields"]["salary"]["quote"])
            if "offer" in off:
                sources.append({"kind": "offer", "monthly": round(f["salary"] / 12), "how": "offered salary divided by 12", "doc": i + 1})

    stubs.sort(key=lambda s: s[0])
    for (pa, _, a, per), (pb, i, b, _) in zip(stubs, stubs[1:], strict=False):
        if "ytd" in a and "ytd" in b and pa.year == pb.year and abs((pb - pa).days - 365 / per) < 3 and b["ytd"] - a["ytd"] != b["gross"]:
            flag("ytd", i, f"Year to date rose by {money(b['ytd'] - a['ytd'])} between stubs, but gross pay is {money(b['gross'])}.", "Please ask payroll for an earnings history for this year.", docs[i]["fields"]["ytd"]["quote"])
    for employer in sorted({s[2].get("employer", "") for s in stubs}):
        mine = [s for s in stubs if s[2].get("employer", "") == employer]
        newest = mine[-1]
        if newest[0] < AS_OF - timedelta(days=45) or newest[0] > AS_OF:
            flag("recent", newest[1], f"The newest stub is dated {newest[0]}, application date {AS_OF}.", "Please send your most recent pay stub.", docs[newest[1]]["fields"]["pay_date"]["quote"])
        sources.append({"kind": "wages", "monthly": round(sum(s[2]["gross"] for s in mine) / len(mine) * newest[3] / 12), "how": f"average gross of {len(mine)} stub(s) × {newest[3]} pay periods ÷ 12" + (f", {employer}" if employer else ""), "doc": newest[1] + 1, "docs": [s[1] + 1 for s in mine]})

    open_ = [x for x in findings if not x["accepted"]]
    statements = {i + 1 for i, d in enumerate(docs) if d["kind"] == "bank statement"}
    for s in sources:
        mine = set(s.pop("docs", [s["doc"]]))
        s["confirmed"] = not any(x["doc"] in mine or x["doc"] in statements and x["check"] in ("balance", "name") for x in open_)
    total = sum(s["monthly"] for s in sources if s["confirmed"])
    if not sources and not open_:
        verdict = "needs a person"
        findings.append({"id": "readable:0:1", "check": "readable", "doc": 0, "problem": "No income source could be confirmed from these documents.", "ask": "Please send proof of your income: pay stubs, a benefits letter or a payout statement, with a bank statement.", "quote": "", "accepted": ""})
        open_ = findings[-1:]
    else:
        verdict = "needs a person" if open_ else ("verified by the reviewer" if findings else "verified")
    message = ""
    if open_:
        asks = list(dict.fromkeys(x["ask"] for x in open_))
        message = f"Hi {applicant.split()[0]},\n\nWe are nearly done checking your application. To finish we need:\n" + "".join(f"- {a}\n" for a in asks) + "\nNothing has been declined. Reply with the files and a person will look at them."
    return {
        "verdict": verdict,
        "monthly_income": total,
        "rent_multiple": round(total / 100 / rent, 2) if rent else None,
        "sources": sources,
        "findings": findings,
        "documents": [{"number": i + 1, **d} for i, d in enumerate(docs)],
        "message": message,
    }
