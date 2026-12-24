"""Every clearing decision is made here, from extracted values and the rules in force. No model is involved."""
import re
from datetime import date, timedelta

KINDS = {"payoff": "Mortgage payoff letter", "insurance": "Homeowners insurance", "tax": "Property tax bill"}
FIELDS = {
    "payoff": ("borrower", "address", "amount", "date"),
    "insurance": ("borrower", "address", "date"),
    "tax": ("borrower", "address", "amount"),
}
LABELS = {
    "payoff": {"amount": "payoff amount", "date": "good-through date"},
    "insurance": {"date": "expiry date"},
    "tax": {"amount": "past-due amount"},
}
DEFAULTS = {"payoff_buffer_days": 3, "insurance_days": 60, "max_cltv": 80}
BALANCE_TOLERANCE = 0.03
ABBREVIATIONS = {"street": "st", "road": "rd", "drive": "dr", "court": "ct", "lane": "ln", "avenue": "ave"}


def words(text: str) -> list[str]:
    return [ABBREVIATIONS.get(w, w) for w in re.findall(r"[a-z0-9]+", (text or "").lower())]


def same_person(found: str, on_file: str) -> bool:
    a, b = words(found), words(on_file)
    return bool(a) and a[0] == b[0] and a[-1] == b[-1]


def same_street(found: str, on_file: str) -> bool:
    a, b = words(found), words(on_file)
    return a[: len(b)] == b


def money(value: float) -> str:
    return f"${value:,.0f}"


def day(value: date) -> str:
    return f"{value:%b} {value.day}, {value.year}"


def checks(kind: str, fields: dict, file: dict, rules: dict) -> list[dict]:
    out = []

    def add(label: str, ok: bool, detail: str, problem: str) -> None:
        out.append({"label": label, "ok": ok, "detail": detail, "problem": problem})

    missing = [LABELS[kind].get(f, f) for f in FIELDS[kind] if fields.get(f) in (None, "")]
    if missing:
        add("Document could be read", False, f"Could not read the {', '.join(missing)}",
            "Document could not be read")
        return out
    add("Name matches the file", same_person(fields["borrower"], file["homeowner"]),
        f"Document says {fields['borrower']}; file says {file['homeowner']}", "Name does not match")
    add("Address matches the file", same_street(fields["address"], file["address"]),
        f"Document says {fields['address']}; file says {file['address']}", "Address does not match")
    funding = file["funding_date"]
    if kind == "payoff":
        amount, good = float(fields["amount"]), date.fromisoformat(fields["date"])
        need = funding + timedelta(days=rules["payoff_buffer_days"])
        add("Payoff letter still good at funding", good >= need,
            f"Good through {day(good)}; needs {day(need)} or later", "Payoff letter expires too soon")
        drift = abs(amount - file["balance"]) / file["balance"]
        add("Payoff close to the balance on file", drift <= BALANCE_TOLERANCE,
            f"{money(amount)} against {money(file['balance'])} on file ({drift:.1%} apart)",
            "Payoff differs from the balance on file")
        cltv = (amount + file["investment"]) / file["home_value"] * 100
        add("Combined loan-to-value within limit", cltv <= rules["max_cltv"],
            f"{cltv:.1f}% after this funding; limit {rules['max_cltv']}%", "Loan-to-value over the limit")
    elif kind == "insurance":
        expires = date.fromisoformat(fields["date"])
        need = funding + timedelta(days=rules["insurance_days"])
        add("Coverage lasts long enough", expires >= need, f"Expires {day(expires)}; needs {day(need)} or later",
            "Insurance ends too soon")
    else:
        due = float(fields["amount"])
        add("No past-due property tax", due == 0, f"Past due: {money(due)}", "Property tax is past due")
    return out


def stage(conditions: list[str]) -> str:
    if "review" in conditions:
        return "Needs review"
    if "missing" in conditions:
        return "Waiting on documents"
    return "Ready to fund"
