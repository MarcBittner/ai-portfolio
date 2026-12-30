"""The tools the model may call. Code checks every figure against the caller's words and does all the arithmetic."""

import re
import sqlite3

FIELDS = {"purpose": "Purpose", "value": "Home price or value", "loan": "Loan amount or balance", "income": "Monthly income", "debts": "Monthly debts", "age": "Age of youngest borrower"}
PURPOSES = {"reverse": r"reverse mortgage", "refinance": r"refinanc", "purchase": r"\bbuy|\bpurchas"}
NUMBER = re.compile(r"\$?\s?(\d[\d,]*(?:\.\d+)?)(?:\s?(k|thousand|million)\b)?", re.I)
SCALE = {"k": 1_000, "thousand": 1_000, "million": 1_000_000}

# Made-up limits for the demo, not any lender's.
PROGRAMS = [("purchase", 0.95, 0.45, None, 0.065), ("refinance", 0.80, 0.45, None, 0.064), ("reverse", 0.50, None, 62, None)]


def numbers(text: str) -> list[float]:
    found = (float(m[1].replace(",", "")) * SCALE.get((m[2] or "").lower(), 1) for m in NUMBER.finditer(text))
    return [n for n in found if n < 1e12]


def caller_lines(transcript: str) -> list[str]:
    return [line.split(":", 1)[1].strip() for line in transcript.splitlines() if line.lower().startswith("caller:")]


def database() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE programs(purpose TEXT PRIMARY KEY, max_ltv REAL, max_dti REAL, min_age INTEGER, rate REAL)")
    db.executemany("INSERT INTO programs VALUES (?,?,?,?,?)", PROGRAMS)
    return db


class Session:
    """One call: the facts accepted so far and the checks run on them."""

    def __init__(self, transcript: str):
        self.lines = caller_lines(transcript)
        self.facts: dict[str, dict] = {}
        self.checks: list[dict] = []
        self.note: dict | None = None

    def record_fact(self, field: str, value, quote: str) -> str:
        if field not in FIELDS:
            raise ValueError(f"unknown field {field}")
        if not quote or not any(quote in line for line in self.lines):
            raise ValueError("the quote is not something the caller said")
        if field == "purpose":
            if value not in PURPOSES or not re.search(PURPOSES[value], quote, re.I):
                raise ValueError(f"the quote does not say the purpose is {value}")
        else:
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise ValueError("the value must be a number")
            if not any(abs(n - value) < 0.5 for n in numbers(quote)):
                raise ValueError(f"the figure {value:,} is not in the quoted words")
        self.facts[field] = {"value": value, "quote": quote}
        return f"recorded {field}"

    def check_program(self) -> str:
        """Ratios and limits, from the accepted facts only."""
        v = {k: f["value"] for k, f in self.facts.items()}
        if "purpose" not in v:
            raise ValueError("record the purpose first")
        max_ltv, max_dti, min_age, rate = database().execute("SELECT max_ltv, max_dti, min_age, rate FROM programs WHERE purpose = ?", (v["purpose"],)).fetchone()
        self.checks = []
        if v.get("value") and v.get("loan") is not None:
            self._check("Loan to value", v["loan"] / v["value"], max_ltv)
        if max_dti and v.get("income") and v.get("loan") is not None and "debts" in v:
            r = rate / 12
            payment = v["loan"] * r / (1 - (1 + r) ** -360)
            self._check(f"Debt to income (estimated payment ${payment:,.0f})", (payment + v["debts"]) / v["income"], max_dti)
        if min_age and "age" in v:
            self.checks.append({"name": "Age", "result": f"{v['age']:g}", "limit": f"at least {min_age}", "ok": v["age"] >= min_age})
        return "; ".join(f"{c['name']}: {c['result']} ({c['limit']}) {'within' if c['ok'] else 'OUTSIDE'}" for c in self.checks) or "not enough facts to check any limit"

    def _check(self, name, ratio, limit):
        self.checks.append({"name": name, "result": f"{ratio:.1%}", "limit": f"at most {limit:.0%}", "ok": ratio <= limit})

    def submit_note(self) -> str:
        if not self.facts:
            raise ValueError("no accepted facts")
        needed = [f for f in FIELDS if f != "age" or self.facts.get("purpose", {}).get("value") == "reverse"]
        self.note = {"facts": [{"field": FIELDS[f], "value": show(f, self.facts[f]["value"]), "quote": self.facts[f]["quote"]} for f in needed if f in self.facts],
                     "ask": [FIELDS[f] for f in needed if f not in self.facts], "checks": self.checks, "decision": "None. A loan officer reviews and decides."}
        return "note ready for the loan officer"


def show(field: str, value) -> str:
    return value if field == "purpose" else f"{value:g}" if field == "age" else f"${value:,.0f}"


TOOLS = [
    {"name": "record_fact", "description": "Record one fact the caller stated. quote must be the caller's exact words and contain the figure.",
     
     "input_schema": {"type": "object", "properties": {"field": {"type": "string", "enum": list(FIELDS)}, "value": {"type": ["string", "number"]},
                                                      "quote": {"type": "string"}}, "required": ["field", "value", "quote"]}},
    {"name": "check_program", "description": "Compute the ratios and compare them with the program limits. Never do arithmetic yourself.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "submit_note", "description": "Hand the note to the loan officer.", "input_schema": {"type": "object", "properties": {}}},
]
