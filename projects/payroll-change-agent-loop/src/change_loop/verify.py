"""The verification step. Nothing here asks a model: a patch is accepted only if every check passes."""

import math

from change_loop import engine

MAX_OPS = 3
KEYS = {
    "set_contrib": {"op", "side", "name", "rate", "cap_monthly"},
    "add_bracket": {"op", "from", "rate"},
    "set_bonus": {"op", "months"},
}


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": ok, "detail": detail}


def schema(patch) -> tuple[bool, str]:
    if not isinstance(patch, dict) or not isinstance(patch.get("ops"), list):
        return False, 'expected {"country": "..", "ops": [..]}'
    if not 1 <= len(patch["ops"]) <= MAX_OPS:
        return False, f"1 to {MAX_OPS} operations allowed, got {len(patch['ops'])}"
    for op in patch["ops"]:
        kind = op.get("op") if isinstance(op, dict) else None
        if kind not in KEYS:
            return False, f"unknown operation {kind!r}; allowed: {', '.join(KEYS)}"
        extra = set(op) - KEYS[kind]
        if extra:
            return False, f"{kind}: unexpected field {sorted(extra)[0]!r}"
        want = KEYS[kind] - {"cap_monthly"}
        if not want <= set(op):
            return False, f"{kind}: missing {sorted(want - set(op))[0]!r}"
        if kind == "set_contrib" and (op["side"] not in ("employee", "employer")
                                      or not isinstance(op["name"], str) or not op["name"].isidentifier()):
            return False, "set_contrib: side must be employee or employer and name a plain word"
        if any(not _num(op[k]) for k in ("rate", "from", "months", "cap_monthly") if op.get(k) is not None):
            return False, f"{kind}: numbers must be numbers"
    return True, f"{len(patch['ops'])} operation(s) in the allowed vocabulary"


def ranges(patch) -> tuple[bool, str]:
    for op in patch["ops"]:
        if op["op"] == "set_contrib":
            if not 0 <= op["rate"] <= 0.5:
                return False, f"contribution rate {op['rate']} is outside 0 to 0.5"
            if op.get("cap_monthly") is not None and op["cap_monthly"] <= 0:
                return False, "monthly ceiling must be positive"
        elif op["op"] == "add_bracket":
            if not 0 <= op["rate"] <= 0.6 or op["from"] <= 0:
                return False, f"bracket from {op['from']} at {op['rate']} is outside 0 to 0.6 above zero"
        elif op["op"] == "set_bonus" and op["months"] not in (0, 1, 2):
            return False, f"extra pays {op['months']} is not 0, 1 or 2"
    return True, "every number is inside its legal-looking range"


def brackets_ok(rules: dict) -> tuple[bool, str]:
    b = rules["brackets"]
    floors, rates = [x[0] for x in b], [x[1] for x in b]
    if floors != sorted(set(floors)):
        return False, "bracket floors are not strictly increasing"
    if any(r2 < r1 for r1, r2 in zip(rates, rates[1:], strict=False)):
        return False, "a higher bracket has a lower rate than the one below it"
    return True, "brackets ascend and rates never fall"


def invariants(after: dict) -> tuple[bool, str]:
    prev = -1.0
    for m in engine.GRID:
        r = engine.calc(after, m)
        if not 0 <= r["net_annual"] <= r["gross_annual"]:
            return False, f"net pay {r['net_annual']} is outside 0 to gross at {m}/month"
        if r["employer_cost"] < r["gross_annual"]:
            return False, f"employer cost below gross at {m}/month"
        if r["net_annual"] < prev:
            return False, f"earning more would pay less at {m}/month"
        prev = r["net_annual"]
    return True, f"net is between 0 and gross and rises with gross at {len(engine.GRID)} salary points"


def acceptance(after: dict, examples: list[dict]) -> list[dict]:
    out = []
    for ex in examples:
        if ex["kind"] == "field":
            got = engine.get_path(engine.calc(after, ex["monthly"]), ex["path"])
            ok = _num(got) and abs(got - ex["expected"]) < 0.01
            out.append(check("example", ok, f"{ex['path']} at {ex['monthly']}/month: expected "
                             f"{ex['expected']:,.2f}, got {got if got is None else format(got, ',.2f')}"))
        else:
            x = ex["taxable"]
            got = (engine.tax_on(after["brackets"], x + 1000) - engine.tax_on(after["brackets"], x)) / 1000
            out.append(check("example", abs(got - ex["rate"]) < 1e-9,
                             f"marginal rate at {x:,} taxable: expected {ex['rate']:.0%}, got {got:.1%}"))
    return out


def run(base: dict, ticket: dict, patch) -> tuple[list[dict], dict | None]:
    ok, msg = schema(patch)
    checks = [check("schema", ok, msg)]
    if not ok:
        return checks, None
    same = patch.get("country") == ticket["country"]
    checks.append(check("country", same, f"patch targets {patch.get('country')!r}, ticket is for {ticket['country']}"))
    ok, msg = ranges(patch)
    checks.append(check("ranges", ok, msg))
    if not (same and ok):
        return checks, None
    before = base[ticket["country"]]
    after = engine.apply_ops(before, patch["ops"])
    touched = engine.changed(before, after)
    stray = [t for t in touched if t not in ticket["scope"]]
    checks.append(check("scope", bool(touched) and not stray,
                        f"changes {', '.join(touched) or 'nothing'}; allowed: {', '.join(ticket['scope'])}"
                        + (f"; outside scope: {', '.join(stray)}" if stray else "")))
    ok, msg = brackets_ok(after)
    checks.append(check("brackets", ok, msg))
    ok, msg = invariants(after) if ok else (False, "skipped: brackets are broken")
    checks.append(check("invariants", ok, msg))
    checks += acceptance(after, ticket["acceptance"])
    return checks, after
