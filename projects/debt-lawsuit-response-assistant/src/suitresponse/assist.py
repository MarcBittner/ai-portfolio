"""Model-assisted reading of uncertain fields. The model proposes; code accepts only values found in the text."""

import json
import re

from . import llm
from .extract import DATE_RE, MONEY_RE, STATE_CODES, STATE_NAMES, Field, money, parse_date

ASSIST_FIELDS = ("amount", "served_date", "state", "service_method")
THRESHOLD = 0.8
SYSTEM = "You read court summons text. Reply with one JSON object and nothing else."


def uncertain(fields: dict[str, Field]) -> list[str]:
    return [n for n in ASSIST_FIELDS if fields[n].confidence < THRESHOLD]


def _all_dates(text: str) -> set[str]:
    found = set()
    for m in DATE_RE.finditer(text):
        d = parse_date(m.group(0))
        if d:
            found.add(d[0].isoformat())
            if m.group("slash"):
                a, b, y = (int(x) for x in m.group("slash").split("/"))
                if a <= 12 and b <= 12:
                    found.add(f"{y:04d}-{b:02d}-{a:02d}")
    return found


def grounded(name: str, value: str, text: str) -> tuple[str | None, str]:
    """Normalised value if `value` is supported by `text`, else None and the reason."""
    value = str(value).strip()
    if name == "amount":
        try:
            v = money(value.replace("$", ""))
        except ValueError:
            return None, "not a number"
        if any(abs(money(m.group(1)) - v) < 0.005 for m in MONEY_RE.finditer(text)):
            return f"{v:.2f}", ""
        return None, f"${v:,.2f} does not appear in the text"
    if name == "served_date":
        d = parse_date(value)
        if d and d[0].isoformat() in _all_dates(text):
            return d[0].isoformat(), ""
        return None, "that date does not appear in the text"
    if name == "state":
        code = value.upper()
        if code in STATE_CODES and (
            re.search(rf"\b{code}\b", text) or any(n in text.lower() for n, c in STATE_NAMES.items() if c == code)
        ):
            return code, ""  # fmt: skip
        return None, "that state is not named in the text"
    if name == "service_method":
        v = value.lower()
        return (v, "") if v in ("personal", "substitute", "mail", "posting") else (None, "not an allowed method")
    return None, "unknown field"


def run(text: str, fields: dict[str, Field], visitor: str = "") -> tuple[dict[str, Field], dict]:
    """Returns the updated fields and a log: model result plus one accept/reject line per proposal."""
    want = uncertain(fields)
    log: dict = {"asked": want, "proposals": [], "model": None}
    if not want:
        return fields, log
    prompt = (
        "Summons text:\n"
        + text[:1400]
        + "\n\nReturn JSON with only these keys: "
        + ", ".join(want)
        + ". amount: the total claimed, number only. served_date: YYYY-MM-DD. state: 2-letter code. "
        "service_method: personal, substitute, mail or posting. Use null if unsure."
    )
    res = llm.complete(SYSTEM, prompt, max_tokens=60, visitor=visitor)
    log["model"] = res.to_dict()
    if not res.answered:
        return fields, log
    m = re.search(r"\{.*\}", res.text, re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except ValueError:
        data = {}
    out = dict(fields)
    for name in want:
        raw = data.get(name)
        if raw in (None, "", "null"):
            continue
        val, why = grounded(name, raw, text)
        log["proposals"].append({"field": name, "proposed": str(raw), "accepted": val is not None, "why": why})
        if val is not None and fields[name].confidence < 0.7:
            out[name] = Field(
                name, val, 0.7, "llm", fields[name].span, "model proposed; value verified present in the text"
            )
    return out, log
