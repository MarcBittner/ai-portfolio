"""Code decides every mark. No model grades a model."""

import re

AMOUNT = re.compile(r"\d[\d,]*(?:\.\d+)?")
IDS = re.compile(r"\b(?:INV|RA|AM\d|OF|SP|BK|PS|DA|TL)-\d+\b")
MONEY = re.compile(r"\d[\d,]*\.\d{2}\b|\$|\bUSD\b|\bdollar", re.I)
CONSTANTS = (1.0, 12.0, 100.0)


def numbers(text):
    """Every number written in a text, as (as written, value, decimals)."""
    out = []
    for raw in AMOUNT.findall(IDS.sub(" ", text)):
        raw = raw.rstrip(",")
        plain = raw.replace(",", "")
        out.append((raw, float(plain), len(plain.partition(".")[2])))
    return out


def same(stated, decimals, value):
    return abs(round(value, decimals) - stated) < 1e-6


def redo(op, values):
    if op == "add":
        return sum(values)
    if op == "subtract":
        return values[0] - sum(values[1:])
    if op == "multiply" and len(values) == 2:
        return values[0] * values[1]
    if op == "percent_of" and len(values) == 2:
        return values[0] * values[1] / 100
    if op == "percent_less" and len(values) == 2:
        return values[0] * (100 - values[1]) / 100
    if op == "count":
        return len(values)
    return None


def unsupported(reply, given, question):
    """Numbers in the reply that stand in nothing the model was given and come from no sum that holds when redone."""
    allowed = [abs(v) for text in [*given, question] for _, v, _ in numbers(text)] + list(CONSTANTS)

    def known(value, decimals):
        # A large amount may be rounded; anything small must be written as it stands.
        return any(same(value, decimals, a) if value >= 100 else abs(value - a) < 0.005 for a in allowed)

    for step in reply["sums"]:
        try:
            values = [float(v) for v in step["values"]]
            result = redo(step["op"], values)
            claimed = float(step["result"])
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        if result is not None and abs(result - claimed) < 0.0051 and all(known(abs(v), 2) for v in values):
            allowed.append(abs(result))
    return [raw for raw, value, decimals in numbers(f"{reply['answer']} {reply['why']}") if not known(value, decimals)]


def mark(expected, reply):
    if reply["cannot_tell"]:
        return "right" if expected.get("none") else "cannot"
    if expected.get("none"):
        return "wrong"
    answer = reply["answer"]
    if not all(re.search(p, answer, re.I) for p in expected.get("patterns", [])):
        return "wrong"
    if "amount" in expected and not any(same(value, decimals, abs(expected["amount"])) for _, value, decimals in numbers(answer)):
        return "wrong"
    return "right"


def states_wrong_money(expected, reply):
    return bool(MONEY.search(reply["answer"]) or ("amount" in expected and re.search(r"\d", reply["answer"])))
