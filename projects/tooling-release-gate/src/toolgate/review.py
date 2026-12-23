from .data import BASE_MEASURED, BOM, CHANGES, FAILURES, FLOAT_DAYS, PRODUCT, REQUIREMENTS, TESTERS

CHANGE_BY_ID = {c["id"]: c for c in CHANGES}
# A failure mode blocks tooling at this risk number, or at severity 9 and above until a fix is verified.
RPN_LIMIT = 100


def _passes(rule: str, value: float, limit: float) -> bool:
    return value <= limit if rule == "max" else value >= limit


def _small_hand_grip(retested: bool) -> float:
    scores = [after if retested else before for _, size, before, after, _ in TESTERS if size == "Small"]
    return round(sum(scores) / len(scores), 1)


def _values(changes: list[str], retested: list[str]) -> dict:
    cost = sum(c for _, _, c, _ in BOM) + sum(CHANGE_BY_ID[i]["cost"] for i in changes)
    mass = sum(m for _, _, _, m in BOM) + sum(CHANGE_BY_ID[i]["mass"] for i in changes)
    values = {"cost": (round(cost, 2), "calculated"), "mass": (mass, "calculated")}
    for key, base in BASE_MEASURED.items():
        value, basis = base, "measured"
        for i in changes:
            change = CHANGE_BY_ID[i]
            if key not in change["effects"]:
                continue
            table = change["effects"] if i in retested else change["predicted"]
            # cycles and drops are replaced by the change; the others move by an amount
            value = table[key] if key == "cycles" else value + table[key]
            if i not in retested:
                basis = "predicted"
        values[key] = (round(value, 1), basis)
    if "C3" in retested and "C3" in changes:
        values["grip"] = (_small_hand_grip(True), "measured")
    return values


def review(changes: list[str], retested: list[str]) -> dict:
    changes = [c["id"] for c in CHANGES if c["id"] in changes]
    values = _values(changes, retested)
    requirements = []
    for r in REQUIREMENTS:
        value, basis = values[r["key"]]
        status = "fail" if not _passes(r["rule"], value, r["limit"]) else "unproven" if basis == "predicted" else "pass"
        source = "User test U-02" if r["key"] == "grip" and "C3" in retested and "C3" in changes else r["source"]
        requirements.append({**r, "source": source, "value": value, "basis": basis, "status": status})

    failures = []
    for f in FAILURES:
        fixed = f["fix"] in changes
        verified = fixed and f["fix"] in retested
        s, o, d = f["after"] if verified else (f["s"], f["o"], f["d"])
        rpn = s * o * d
        if f["fix"] is None:
            status = "controlled"
        elif verified:
            status = "closed"
        elif fixed:
            status = "awaiting retest"
        else:
            status = "open" if rpn >= RPN_LIMIT or s >= 9 else "watch"
        failures.append({"id": f["id"], "item": f["item"], "mode": f["mode"], "effect": f["effect"], "s": s, "o": o,
                         "d": d, "rpn": rpn, "status": status, "fix": f["fix"], "why": f["why"]})

    waiting = [i for i in changes if i not in retested]
    blockers = [f"{r['name']}: {r['value']} {r['unit']}, limit {r['limit']}" for r in requirements
                if r["status"] == "fail"]
    blockers += [f"Failure mode {f['id']}: {f['mode'].lower()}" for f in failures if f["status"] == "open"]
    blockers += [f"Change {i} has no retest result ({CHANGE_BY_ID[i]['retest']})" for i in waiting]
    days = max((CHANGE_BY_ID[i]["days"] for i in changes), default=0)
    return {
        "product": PRODUCT,
        "ready": not blockers,
        "blockers": blockers,
        "requirements": requirements,
        "changes": [{**{k: c[k] for k in ("id", "title", "part", "from", "to", "cost", "mass", "retest", "days")},
                     "applied": c["id"] in changes, "retested": c["id"] in retested and c["id"] in changes}
                    for c in CHANGES],
        "failures": failures,
        "testers": [{"id": t, "hand": size, "comfort": after if "C3" in retested and "C3" in changes else before,
                     "said": said} for t, size, before, after, said in TESTERS],
        "bom": [{"part": p, "name": n, "cost": c, "mass": m,
                 "changes": [i for i in changes if CHANGE_BY_ID[i]["part"] == p]} for p, n, c, m in BOM],
        "schedule": {"retest_days": days, "float_days": FLOAT_DAYS - days},
    }


def change_record(changes: list[str], retested: list[str]) -> str:
    result = review(changes, retested)
    applied = [c for c in CHANGES if c["id"] in changes]
    lines = [
        f"DESIGN CHANGE RECORD: {PRODUCT['name']}, {PRODUCT['stage']}",
        "To: factory engineering team",
        "Status: " + ("RELEASED FOR TOOLING" if result["ready"] else "DRAFT. DO NOT CUT TOOLING."),
        "",
    ]
    for n, c in enumerate(applied, 1):
        lines += [
            f"{n}. {c['title']} (change {c['id']}, part {c['part']})",
            f"   Now:      {c['from']}",
            f"   Change to: {c['to']}",
            f"   Accept if: {c['accept']}",
            f"   Evidence: {c['retest']}: " + ("done" if c["id"] in retested else "NOT YET RUN"),
            f"   Per unit: {c['cost']:+.2f} USD, {c['mass']:+d} g",
            "   Reply with: a marked-up drawing and the sample ship date.",
            "",
        ]
    if result["blockers"]:
        lines.append("Open before tooling:")
        lines += [f"- {b}" for b in result["blockers"]]
    return "\n".join(lines).rstrip() + "\n"
