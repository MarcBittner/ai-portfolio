"""All checks are deterministic code over integer cents. Each finding names its evidence."""

from concurrent.futures import ThreadPoolExecutor

from . import mapping
from .data import BY_CODE, CHANGE_ORDERS, ERP, RETAINAGE_PCT, usd

CHECKS = ["LINE_MATH", "RETAINAGE", "OVERBILL", "PREV_LINE_MISMATCH", "TOTAL_MISMATCH",
          "CO_UNKNOWN", "CO_NOT_APPROVED", "CO_AMOUNT", "WAIVER_AMOUNT", "WAIVER_UNSIGNED",
          "WAIVER_DATE", "UNMAPPED"]
BLOCK = {"LINE_MATH", "RETAINAGE", "OVERBILL", "PREV_LINE_MISMATCH", "TOTAL_MISMATCH", "CO_UNKNOWN",
         "CO_NOT_APPROVED", "CO_AMOUNT", "WAIVER_AMOUNT", "WAIVER_UNSIGNED", "WAIVER_DATE"}


def _f(code, where, msg, **ev):
    return {"check": code, "severity": "block" if code in BLOCK else "review", "where": where,
            "message": msg, "evidence": ev}


def reconcile(app: dict, map_lines=True, disable: tuple[str, ...] = (), visitor: str = "") -> dict:
    findings, mapped = [], []
    comp_total = 0
    prior_by_code: dict[str, int] = {}

    if map_lines:
        with ThreadPoolExecutor(max_workers=4) as pool:
            maps = list(pool.map(lambda r: mapping.resolve(r["desc"], visitor), app["lines"]))
    else:
        maps = [mapping.resolve_rules(r["desc"]) for r in app["lines"]]

    for r, m in zip(app["lines"], maps, strict=True):
        code = m["code"]
        mapped.append({"no": r["no"], "desc": r["desc"], "code": code,
                       "budget": BY_CODE[code].name if code else None, **{k: m[k] for k in ("by", "note")},
                       "flag": bool(m.get("flag"))})
        if code is None:
            findings.append(_f("UNMAPPED", f"line {r['no']}", "no budget line matches this description"))
            continue
        b = BY_CODE[code]
        calc = r["prev"] + r["this"] + r["stored"]
        comp_total += calc
        prior_by_code[code] = prior_by_code.get(code, 0) + r["prev"]
        if r["completed"] != calc:
            findings.append(_f("LINE_MATH", f"line {r['no']}",
                               f"completed shows {usd(r['completed'])}, previous + this period + stored is {usd(calc)}",
                               claimed=r["completed"], computed=calc))
        if r["scheduled"] != b.scheduled:
            findings.append(_f("TOTAL_MISMATCH", f"line {r['no']}",
                               f"scheduled value {usd(r['scheduled'])} differs from budget {usd(b.scheduled)}",
                               claimed=r["scheduled"], budget=b.scheduled))
        if calc > b.scheduled:
            findings.append(_f("OVERBILL", f"line {r['no']}",
                               f"completed {usd(calc)} exceeds scheduled value {usd(b.scheduled)}",
                               over=calc - b.scheduled))
        if r["prev"] != b.prev:
            findings.append(_f("PREV_LINE_MISMATCH", f"line {r['no']}",
                               f"previous billing {usd(r['prev'])} but the ERP shows {usd(b.prev)}",
                               claimed=r["prev"], erp=b.prev))

    co_this = 0
    for c in app["cos"]:
        ref = CHANGE_ORDERS.get(c["id"])
        calc = c["prev"] + c["this"]
        comp_total += calc
        co_this += c["this"]
        if ref is None:
            findings.append(_f("CO_UNKNOWN", c["id"], f"{c['id']} is not in the change-order register",
                               billed=calc))
            continue
        if ref["status"] != "approved":
            findings.append(_f("CO_NOT_APPROVED", c["id"], f"{c['id']} is {ref['status']}, not approved",
                               billed=calc))
        if c["amount"] != ref["amount"]:
            findings.append(_f("CO_AMOUNT", c["id"],
                               f"amount {usd(c['amount'])} differs from the register {usd(ref['amount'])}",
                               claimed=c["amount"], register=ref["amount"]))
        if c["prev"] != ref["prev"]:
            findings.append(_f("PREV_LINE_MISMATCH", c["id"],
                               f"previous billing {usd(c['prev'])} but the ERP shows {usd(ref['prev'])}"))

    if app["retainage_pct"] != RETAINAGE_PCT:
        findings.append(_f("RETAINAGE", "header",
                           f"retainage rate {app['retainage_pct']}% but the contract says {RETAINAGE_PCT}%"))
    held = comp_total * RETAINAGE_PCT // 100
    prior = sum(r["prev"] for r in app["lines"]) + sum(c["prev"] for c in app["cos"])
    prev_cert = prior - prior * RETAINAGE_PCT // 100
    due = comp_total - held - prev_cert
    cl = app["claimed"]
    if cl["retainage"] != held and app["retainage_pct"] == RETAINAGE_PCT:
        findings.append(_f("RETAINAGE", "totals", f"retainage {usd(cl['retainage'])}, contract rate gives {usd(held)}"))
    if cl["completed"] != comp_total:
        findings.append(_f("TOTAL_MISMATCH", "totals",
                           f"total completed {usd(cl['completed'])}, lines add to {usd(comp_total)}"))
    if cl["prev_cert"] != ERP["paid_net"]:
        findings.append(_f("PREV_LINE_MISMATCH", "totals",
                           f"previous certificates {usd(cl['prev_cert'])}, ERP paid {usd(ERP['paid_net'])}",
                           claimed=cl["prev_cert"], erp=ERP["paid_net"]))
    w = app["waiver"]
    if w["amount"] != due:
        findings.append(_f("WAIVER_AMOUNT", "lien waiver",
                           f"waiver covers {usd(w['amount'])}, payment due computes to {usd(due)}",
                           waiver=w["amount"], due=due))
    if not w["signed"]:
        findings.append(_f("WAIVER_UNSIGNED", "lien waiver", "waiver is not signed"))
    if w["through"] < app["period"]:
        findings.append(_f("WAIVER_DATE", "lien waiver",
                           f"waiver runs through {w['through']}, period ends {app['period']}"))

    unsure = {f"line {m['no']}" for m in mapped if m["flag"]}
    for f in findings:
        f["uncertain"] = f["where"] in unsure
    findings = [f for f in findings if f["check"] not in disable]
    blockers = [f for f in findings if f["severity"] == "block"]
    return {"mapped": mapped, "findings": findings, "decision": "hold" if blockers else
            ("review" if findings else "approve"),
            "figures": {"completed": comp_total, "retainage": held, "previous_certificates": prev_cert,
                        "payment_due": due, "claimed_due": cl["due"], "co_this_period": co_this}}
