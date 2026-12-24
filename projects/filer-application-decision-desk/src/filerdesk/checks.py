"""The house rules that compare the form with the document. Each result says which values it used."""

import re
from datetime import date

RULES_VERSION = "2026-12"
SIGNATURE_DAYS = 90
MAY_SIGN = {
    "managing member", "general partner", "president", "chief executive officer", "chief financial officer",
    "treasurer", "secretary", "director", "trustee",
}  # fmt: skip
SUFFIXES = {
    "llc", "lp", "llp", "inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "plc",
}  # fmt: skip

PASS, REVIEW, FAIL = "PASS", "REVIEW", "FAIL"


def words(name: str) -> list[str]:
    return re.sub(r"[^\w ]", "", name.casefold().replace("&", " and ")).split()


def core(name: str) -> list[str]:
    out = words(name)
    while len(out) > 1 and out[-1] in SUFFIXES:
        out.pop()
    return out


def show(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{d:%B} {d.day}, {d.year}"


def run(form: dict, reading: dict, submitted_on: str, already: str | None) -> list[dict]:
    """already is the number of another approved application with the same tax number, if there is one."""
    out = []

    def add(key, title, rule, uses, test, said=None):
        missing = [reading[u] for u in uses if reading[u]["value"] is None]
        if missing:
            result, detail = FAIL, "; ".join(f"{m['label']}: {m['problem']}" for m in missing) + "."
        else:
            result, detail = test(*(reading[u]["value"] for u in uses))
        out.append(
            {
                "key": key,
                "title": title,
                "rule": rule,
                "form": said,
                "document": [
                    {"label": reading[u]["label"], "value": _plain(reading[u]["value"]), "line": reading[u]["line"]} for u in uses
                ],
                "result": result,
                "detail": detail,
            }
        )

    def entity(value):
        if words(value) == words(form["entity"]):
            return PASS, "The names are the same."
        if core(value) == core(form["entity"]):
            return REVIEW, "The names differ only in the company ending. An examiner has to say why that is fine."
        return FAIL, f"The form is for {form['entity']}, the document is for {value}."

    def signer(value, signature):
        if words(signature) != words(value):
            return FAIL, f"{value} makes the statement, but {signature} signed it."
        if words(value) != words(form["signer"]):
            return FAIL, f"The form names {form['signer']}, the document names {value}."
        return PASS, "The person on the form made the statement and signed it."

    def title(value):
        if " ".join(words(value)) in MAY_SIGN:
            return PASS, f"A {value} may sign for the applicant."
        return REVIEW, f"{value} is not on the list of titles that may sign. An examiner has to say what allows it."

    def tax(value):
        if value == form["tax_number"]:
            return PASS, "The numbers are the same."
        return FAIL, f"The form says {form['tax_number']}, the document says {value}."

    def fresh(value):
        age = (date.fromisoformat(submitted_on) - date.fromisoformat(value)).days
        if age < 0:
            return FAIL, f"Signed on {show(value)}, after it was submitted on {show(submitted_on)}."
        if age > SIGNATURE_DAYS:
            return FAIL, f"Signed {age} days before it was submitted. The limit is {SIGNATURE_DAYS}."
        if age == 0:
            return PASS, "Signed on the day it was submitted."
        return PASS, f"Signed {age} day{'' if age == 1 else 's'} before it was submitted."

    def sworn(signed, before_notary):
        if before_notary == signed:
            return PASS, "Signed and sworn on the same day."
        if before_notary < signed:
            return FAIL, f"Sworn on {show(before_notary)}, before it was signed on {show(signed)}."
        return REVIEW, f"Sworn on {show(before_notary)}, but signed earlier, on {show(signed)}."

    def commission(before_notary, expires):
        if expires >= before_notary:
            return PASS, f"The commission was good until {show(expires)}."
        return FAIL, f"The commission ended on {show(expires)}, before the statement was sworn on {show(before_notary)}."

    def once(value):
        if already:
            return FAIL, f"{already} already gave access under {value}."
        return PASS, "No other approved application uses this tax number."

    add("entity", "Same applicant", "The document is for the applicant on the form.", ["entity"], entity, form["entity"])
    add("signer", "Same person", "The person named on the form made the statement and signed it.",
        ["signer", "signature"], signer, form["signer"])  # fmt: skip
    add("title", "May sign", "The signer's title lets them act for the applicant.", ["title"], title)
    add("tax_number", "Same tax number", "The tax number is the same in both.", ["tax_number"], tax, form["tax_number"])
    add("fresh", "Signed recently", f"Signed at most {SIGNATURE_DAYS} days before it was submitted.",
        ["signed_on"], fresh, f"Submitted {show(submitted_on)}")  # fmt: skip
    add("sworn", "Sworn when signed", "The notary heard the statement on the day it was signed.",
        ["signed_on", "sworn_on"], sworn)  # fmt: skip
    add("commission", "Notary in office", "The notary's commission had not ended on that day.",
        ["sworn_on", "commission_expires"], commission)  # fmt: skip
    add("once", "First access", "The applicant does not have access already.", ["tax_number"], once)
    return out


def _plain(value):
    return show(value) if value and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) else value


def outcome(checks: list[dict]) -> str:
    results = {c["result"] for c in checks}
    return FAIL if FAIL in results else REVIEW if REVIEW in results else PASS
