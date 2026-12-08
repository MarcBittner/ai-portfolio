"""Checks a model's narration against code-computed facts. Drift means the code's text replaces it."""

import re
from datetime import date

from .analysis import DEFENCES, date_s
from .extract import DATE_RE, MONEY_RE, money, parse_date

ID_RE = re.compile(r"\bD-[A-Z]+(?:-\d+)?\b")
DAYS_RE = re.compile(r"\b(\d+)\s+days?\b", re.I)


def check_narration(text: str, analysis: dict) -> dict:
    """Returns {text, dropped_ids, drift, overridden}. Unknown ids are removed; any wrong number overrides the text."""
    applicable = {d["id"] for d in analysis["defences"] if d["status"] == "applies"}
    dropped = sorted({i for i in ID_RE.findall(text) if i not in DEFENCES or i not in applicable})
    kept = text
    for i in dropped:
        kept = re.sub(rf"\[?\b{re.escape(i)}\b\]?", "", kept)
    kept = re.sub(r"\s+([.,;])", r"\1", re.sub(r"\s{2,}", " ", kept)).strip()

    allowed_money = set()
    fa = analysis["fields"]["amount"]["value"]
    if fa:
        allowed_money.add(round(float(fa), 2))
    dl = analysis["deadline"]
    allowed_dates = {analysis["as_of"]}
    sv = analysis["fields"]["served_date"]["value"]
    if sv:
        allowed_dates.add(sv)
    allowed_days = set()
    if dl:
        allowed_dates.add(dl["date"])
        allowed_days |= {dl["days"], dl["days_left"], abs(dl["days_left"])}

    drift = []
    for m in MONEY_RE.finditer(text):
        if round(money(m.group(1)), 2) not in allowed_money:
            drift.append({"kind": "amount", "said": m.group(0), "computed": f"${float(fa):,.2f}" if fa else "none"})
    for m in DATE_RE.finditer(text):
        p = parse_date(m.group(0))
        if p and p[0].isoformat() not in allowed_dates:
            drift.append(
                {
                    "kind": "date",
                    "said": m.group(0),
                    "computed": date_s(date.fromisoformat(dl["date"])) if dl else "none",
                }
            )
    for m in DAYS_RE.finditer(text):
        if int(m.group(1)) not in allowed_days:
            drift.append({"kind": "days", "said": m.group(0), "computed": str(dl["days_left"]) if dl else "none"})
    return {
        "text": analysis["template_narration"] if drift else kept,
        "dropped_ids": dropped,
        "drift": drift,
        "overridden": bool(drift),
    }


BAD_MODEL_OUTPUT = (
    "You owe $4,300.00 and your answer is due March 3, 2027, which is 12 days away. "
    "Defences that apply: [D-SOL] [D-ESTOPPEL-9]."
)
