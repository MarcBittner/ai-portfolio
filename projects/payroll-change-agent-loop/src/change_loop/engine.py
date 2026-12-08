"""Payroll rules as data, the calculator, and the patch operations the agent may use."""

import copy
import math

ILLUSTRATIVE = "Illustrative rates for a demo, not tax advice."

RULES = {
    "DE": {
        "name": "Germany",
        "brackets": [[0, 0.0], [11000, 0.14], [60000, 0.30], [280000, 0.42]],
        "employee": {"pension": {"rate": 0.093, "cap_monthly": 7100}, "health": {"rate": 0.073, "cap_monthly": 5000}},
        "employer": {"pension": {"rate": 0.093, "cap_monthly": 7100}, "health": {"rate": 0.073, "cap_monthly": 5000}},
        "bonus_months": 0,
    },
    "BR": {
        "name": "Brazil",
        "brackets": [[0, 0.0], [27000, 0.075], [40000, 0.15], [55000, 0.225], [70000, 0.275]],
        "employee": {"inss": {"rate": 0.11, "cap_monthly": 7500}},
        "employer": {"inss": {"rate": 0.20, "cap_monthly": None}},
        "bonus_months": 0,
    },
    "PT": {
        "name": "Portugal",
        "brackets": [[0, 0.13], [8000, 0.23], [30000, 0.35], [60000, 0.43]],
        "employee": {"social": {"rate": 0.11, "cap_monthly": None}},
        "employer": {"social": {"rate": 0.2375, "cap_monthly": None}},
        "bonus_months": 2,
    },
    "ES": {
        "name": "Spain",
        "brackets": [[0, 0.19], [12450, 0.24], [20200, 0.30], [35200, 0.37], [60000, 0.45]],
        "employee": {"social": {"rate": 0.0635, "cap_monthly": 4720}},
        "employer": {"social": {"rate": 0.30, "cap_monthly": 4720}},
        "bonus_months": 2,
    },
}

GRID = [1500, 3000, 4500, 6000, 9000, 12000, 20000]


def fresh() -> dict:
    return copy.deepcopy(RULES)


def tax_on(brackets: list, taxable: float) -> float:
    parts = []
    for i, (floor, rate) in enumerate(brackets):
        top = brackets[i + 1][0] if i + 1 < len(brackets) else math.inf
        if taxable > floor:
            parts.append((min(taxable, top) - floor) * rate)
    return math.fsum(parts)


def _contrib(c: dict, monthly: float, pays: int) -> float:
    base = monthly if c["cap_monthly"] is None else min(monthly, c["cap_monthly"])
    return round(base * c["rate"] * pays, 2)


def calc(rules: dict, monthly: float) -> dict:
    pays = 12 + rules["bonus_months"]
    gross = round(monthly * pays, 2)
    emp = {k: _contrib(c, monthly, pays) for k, c in rules["employee"].items()}
    er = {k: _contrib(c, monthly, pays) for k, c in rules["employer"].items()}
    tax = round(tax_on(rules["brackets"], gross - math.fsum(emp.values())), 2)
    return {"gross_annual": gross, "employee": emp, "employer": er, "tax": tax,
            "net_annual": round(gross - math.fsum(emp.values()) - tax, 2),
            "employer_cost": round(gross + math.fsum(er.values()), 2)}


def components(rules: dict) -> dict:
    out = {"tax.brackets": rules["brackets"], "bonus": rules["bonus_months"]}
    for side in ("employee", "employer"):
        for name, c in rules[side].items():
            out[f"{side}.{name}"] = c
    return out


def changed(before: dict, after: dict) -> list[str]:
    a, b = components(before), components(after)
    return sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def get_path(result: dict, path: str):
    node = result
    for part in path.split("."):
        node = node.get(part) if isinstance(node, dict) else None
    return node


OPS = {
    "set_contrib": "side (employee|employer), name, rate (0-0.5), cap_monthly (number or null)",
    "add_bracket": "from (annual taxable amount), rate (0-0.6)",
    "set_bonus": "months (0-2 extra monthly pays per year)",
}


def apply_ops(rules: dict, ops: list[dict]) -> dict:
    out = copy.deepcopy(rules)
    for op in ops:
        kind = op["op"]
        if kind == "set_contrib":
            out[op["side"]][op["name"]] = {"rate": op["rate"], "cap_monthly": op.get("cap_monthly")}
        elif kind == "add_bracket":
            bs = [b for b in out["brackets"] if b[0] != op["from"]] + [[op["from"], op["rate"]]]
            out["brackets"] = sorted(bs)
        elif kind == "set_bonus":
            out["bonus_months"] = op["months"]
    return out
