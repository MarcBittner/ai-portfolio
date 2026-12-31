import re


def money(cents):
    return f"${cents / 100:,.2f}"


def norm_part(part):
    """Part numbers are typed with any dash, space or none."""
    return re.sub(r"[^A-Z0-9]", "", str(part).upper())


def plural(qty, unit):
    if qty == 1:
        return f"1 {unit}"
    return f"{qty} {unit}{'es' if unit.endswith(('x', 's')) else 's'}"
