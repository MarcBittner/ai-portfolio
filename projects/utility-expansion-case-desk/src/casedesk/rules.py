"""Every figure is computed here. The draft and the checker use only these figures."""
import re

from . import data

SCENARIOS = (("Low", 0.5), ("Expected", 1.0), ("High", 1.5))


def outcome(account: dict, module: str, adoption_pct: float, value_per_kw: float) -> tuple[float, float]:
    """(measurable outcome, its yearly value in dollars) for the utility."""
    a, meters = adoption_pct / 100, account["meters"]
    if module in ("ev", "peak"):
        share, kw = (account["ev_share"], data.KW_PER_EV) if module == "ev" else (account["ac_share"], data.KW_PER_AC)
        mw = meters * share * a * kw / 1000
        return mw, mw * 1000 * value_per_kw
    if module == "bill":
        calls = account["calls"] * data.HIGH_BILL_SHARE * a
        return calls, calls * data.COST_PER_CALL
    mwh = meters * account["high_use_share"] * a * data.KWH_PER_HOME / 1000
    return mwh, mwh * 1000 * data.VALUE_PER_KWH


def case(key: str, module: str, adoption_pct: float | None = None, price: float | None = None,
         value_per_kw: float = data.VALUE_PER_KW) -> dict:
    acc, mod = data.ACCOUNTS[key], data.MODULES[module]
    adoption_pct = mod["adoption"] if adoption_pct is None else adoption_pct
    price = mod["price"] if price is None else price
    amount, value = outcome(acc, module, adoption_pct, value_per_kw)
    fee = acc["meters"] * price
    net3 = 3 * (value - fee) - mod["setup"]
    per_point = outcome(acc, module, 1, value_per_kw)[1]
    breakeven = (fee + mod["setup"] / 3) / per_point if per_point else None
    return {
        "account": key, "account_name": acc["name"], "module": module, "module_name": mod["name"],
        "goal": acc["goal"], "how": mod["how"], "meters": acc["meters"], "unit": mod["unit"],
        "adoption_pct": adoption_pct, "price": price, "value_per_kw": value_per_kw, "setup": mod["setup"],
        "outcome": round(amount, 1), "value": round(value), "fee": round(fee), "net3": round(net3),
        "ratio": round(3 * value / (3 * fee + mod["setup"]), 2),
        "breakeven_pct": None if breakeven is None or breakeven > 100 else round(breakeven, 1),
        "scenarios": [
            {"name": n, "adoption_pct": round(min(100, adoption_pct * f), 1),
             "net3": round(3 * (outcome(acc, module, min(100, adoption_pct * f), value_per_kw)[1] - fee) - mod["setup"])}
            for n, f in SCENARIOS
        ],
    }


def ranked(key: str) -> list[dict]:
    open_modules = [m for m in data.MODULES if m not in data.ACCOUNTS[key]["owned"]]
    return sorted((case(key, m) for m in open_modules), key=lambda c: -c["net3"])


def money(x: float) -> str:
    sign, x = ("-" if x < 0 else ""), abs(x)
    if x >= 1_000_000:
        return f"{sign}${x / 1_000_000:.2f} million"
    return f"{sign}${x:,.0f}"


def amount_text(c: dict) -> str:
    return f"{c['outcome']:,.1f} {c['unit']}" if c["unit"] == "MW off peak" else f"{c['outcome']:,.0f} {c['unit']}"


def draft(c: dict) -> str:
    be = (f"The case breaks even when {c['breakeven_pct']:g}% take part."
          if c["breakeven_pct"] is not None else "At this price the case does not break even.")
    return (
        f"{c['account_name']}: {c['goal'].lower()}.\n\n"
        f"We propose {c['module_name'].lower()} across {c['meters']:,} meters. {c['how']}\n\n"
        f"If {c['adoption_pct']:g}% take part, the estimate is {amount_text(c)} a year, worth {money(c['value'])} "
        f"a year. The fee is {money(c['fee'])} a year plus {money(c['setup'])} once. "
        f"Over 3 years the net is {money(c['net3'])}. {be}\n\n"
        "These are estimates from stated assumptions. We suggest a pilot that measures them before a wider rollout."
    )


def sample_ai_text(c: dict) -> str:
    """A plausible AI-written pitch with faults planted in it, for the checker."""
    return (
        f"{c['account_name']} will save {money(c['value'] * 1.4)} a year with {c['module_name'].lower()}. "
        f"We guarantee {c['adoption_pct'] * 2:g}% of customers take part, across {c['meters']:,} meters. "
        f"The fee is {money(c['fee'])} a year, and results arrive within 30 days."
    )


NUMBER = re.compile(r"(?<![\w.])(-)?(\$)?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(million\b|thousand\b|[MK]\b|%)?", re.IGNORECASE)
RISKY = {
    r"\bguarantee\w*": "Promises a result. Only Legal may commit to one.",
    r"\bwill (?:save|cut|reduce|deliver)\b": "States an estimate as a fact. Say 'we estimate'.",
    r"\b(?:ensures?|proven|certified|best[- ]in[- ]class|industry[- ]leading)\b": "Claim with no source in the fact list.",
}
SCALE = {"million": 1e6, "m": 1e6, "thousand": 1e3, "k": 1e3}


def figures(c: dict) -> dict[str, list[float]]:
    percent = [c["adoption_pct"]] + [s["adoption_pct"] for s in c["scenarios"]]
    if c["breakeven_pct"] is not None:
        percent.append(c["breakeven_pct"])
    plain = [c["meters"], c["outcome"], 3]
    dollars = [c["value"], c["fee"], c["setup"], c["net3"], c["price"], c["value_per_kw"]]
    dollars += [s["net3"] for s in c["scenarios"]]
    return {"plain": plain, "percent": percent, "dollars": dollars}


def check(c: dict, text: str) -> dict:
    known = figures(c)
    issues, supported = [], 0
    for m in NUMBER.finditer(text):
        minus, dollar, whole, frac, suffix = m.groups()
        scale = SCALE.get((suffix or "").lower(), 1)
        number = float(whole.replace(",", "") + (frac or "")) * scale * (-1 if minus else 1)
        # Half a unit of the last digit written: "$1.34 million" may stand for 1,335,000 to 1,345,000.
        slack = 0.5 * 10 ** -(len(frac) - 1 if frac else 0) * scale + 1e-9
        pool = known["dollars" if dollar else "percent" if suffix == "%" else "plain"]
        if any(abs(number - k) <= slack for k in pool):
            supported += 1
        else:
            issues.append({"found": m.group().strip(), "why": "No computed figure matches this number."})
    for pattern, why in RISKY.items():
        issues += [{"found": m.group(), "why": why} for m in re.finditer(pattern, text, re.IGNORECASE)]
    return {"issues": issues, "supported": supported, "ok": not issues and bool(text.strip())}


def rfp(manual: dict[str, str], reviewed: list[str]) -> dict:
    rows = []
    for qid, question in data.QUESTIONS:
        fact = next((f for f in data.FACTS if any(k in question.lower() for k in f["keys"])), None)
        typed = manual.get(qid, "").strip()
        answer = typed or (fact["text"] if fact else "")
        source = "typed by you" if typed else (f"{fact['id']}, {fact['owner']}" if fact else "")
        state = "Needs an expert" if not answer else ("Reviewed" if qid in reviewed else "Drafted")
        rows.append({"id": qid, "question": question, "answer": answer, "source": source, "state": state})
    counts = {s: sum(r["state"] == s for r in rows) for s in ("Needs an expert", "Drafted", "Reviewed")}
    return {"rows": rows, "counts": counts, "ready": counts["Reviewed"] == len(rows), "due": data.RFP_DUE}
