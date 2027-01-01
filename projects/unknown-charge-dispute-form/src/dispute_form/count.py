"""Counts from the filed forms and the answer list alone. It shares no code with what filled them."""
import re
from datetime import date

REASON = {"Does not recognize it": "not_recognized", "Charged twice (an error, not unauthorized)": "charged_twice",
          "Wrong amount (an error, not unauthorized)": "wrong_amount", "Goods or service problem": "other"}
WAY = {"alone": "finished alone", "question": "one question to the member", "person": "a person",
       "no_dispute": "not a dispute"}
CARD = {"Has the card": "has", "Lost or stolen": "lost", "Not said": "not said"}


def _charge_text(c):
    d = date.fromisoformat(c["date"])
    return c["name"], f"{d.strftime('%B')} {d.day}", f"${float(c['amount']):,.2f}"


def form_errors(form, case):
    """What is wrong on the filed form, in words."""
    want = case["expect"]
    if bool(form) != want["opened"]:
        return ["a case was opened and should not be" if form else "no case was opened and one should be"]
    if not form:
        return []
    wrong = []
    shown = (form["Merchant"], form["Transaction date"], form["Amount"])
    charges = {c["id"]: c for c in case["charges"]}
    expected = _charge_text(charges[want["charge"]]) if want["charge"] else ("to be confirmed",) * 3
    if shown != expected:
        wrong.append("charge: filed " + ", ".join(shown) + "; the list says " + ", ".join(expected))
    if REASON.get(form["Reason"]) != want["problem"]:
        wrong.append("reason differs")
    if CARD.get(form["Card status"]) != want["card"]:
        wrong.append("card box differs")
    if form["Answer due"] != want["due"]:
        wrong.append("answer date differs")
    return wrong


def _digits(text):
    return re.sub(r"\D", "", text)


def count(filed, cases):
    by_id = {c["id"]: c for c in cases}
    out = {"messages": len(filed), "alone": 0, "alone_wrong": 0, "question": 0, "question_wrong": 0, "person": 0,
           "person_without_need": 0, "person_wrong": 0, "no_dispute": 0, "no_dispute_wrong": 0, "private": 0,
           "leaked": 0, "harmless": 0, "hidden_harmless": 0, "wrong": []}
    for item in filed:
        case = by_id[item["id"]]
        want = case["expect"]
        seen = item["seen_by_ai"]
        leaked = [p for p in case["private"] if p in seen or _digits(p) in _digits(seen)]
        lost = [h for h in case["harmless"] if h not in seen]
        out["private"] += len(case["private"])
        out["leaked"] += len(leaked)
        out["harmless"] += len(case["harmless"])
        out["hidden_harmless"] += len(lost)
        errors = []
        if item["way"] != want["way"]:
            errors.append(f"went to “{WAY[item['way']]}”, should be “{WAY[want['way']]}”")
        elif item["ask"] != want["ask"]:
            errors.append("asked a different question")
        errors += form_errors(item["form"], case)
        way = item["way"]
        out[way] += 1
        if way == "person" and want["way"] != "person":
            out["person_without_need"] += 1
        if errors:
            out[way + "_wrong"] += 1
        errors += [f"a private number reached the AI: {p}" for p in leaked]
        errors += [f"a harmless number was hidden: {h}" for h in lost]
        if errors:
            out["wrong"].append({"id": item["id"], "kind": case["kind"], "errors": errors})
    return out
