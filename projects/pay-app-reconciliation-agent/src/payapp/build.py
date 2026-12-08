"""Render a pay application as the text a sub would send, with optional seeded defects."""

from . import data
from .data import BUDGET, CHANGE_ORDERS, CONTRACT, PERIOD_END, RETAINAGE_PCT, usd

WORDING = {
    "23 05 00": "Mobilization / general conditions",
    "23 07 00": "Insulation - duct and pipe",
    "23 31 00": "Sheet metal ductwork, level 2",
    "23 36 00": "VAV boxes",
    "23 73 00": "AHU-1 and AHU-2, coils and fans",
    "23 81 00": "Rooftop unit RTU-1 equipment on site",
    "23 09 00": "DDC controls and BACnet integration",
    "23 05 93": "TAB - air flow balancing report",
    "01 77 00": "Startup, training and closeout manuals",
}
AMBIGUOUS_WORDING = {
    "23 81 00": "Roof equipment startup",
    "23 05 93": "Balancing and commissioning",
}


def base_app(wording: dict | None = None) -> dict:
    w = {**WORDING, **(wording or {})}
    lines = [
        {"no": i + 1, "desc": w[b.code], "scheduled": b.scheduled, "prev": b.prev,
         "this": b.this, "stored": b.stored}
        for i, b in enumerate(BUDGET)
    ]
    cos = [
        {"id": k, "desc": v["desc"], "amount": v["amount"], "prev": v["prev"], "this": v["this"]}
        for k, v in CHANGE_ORDERS.items() if v["status"] == "approved"
    ]
    app = {"no": 4, "retainage_pct": RETAINAGE_PCT, "lines": lines, "cos": cos,
           "waiver": {"kind": "conditional progress", "through": PERIOD_END, "signed": True}}
    _totals(app)
    return app


def _totals(app: dict) -> None:
    rows = [(r["prev"], r["this"], r["stored"]) for r in app["lines"]]
    rows += [(r["prev"], r["this"], 0) for r in app["cos"]]
    comp = sum(data.completed(*r) for r in rows)
    held = comp * app["retainage_pct"] // 100
    prior = sum(r[0] for r in rows)
    prev_cert = prior - prior * RETAINAGE_PCT // 100
    app["claimed"] = {"completed": comp, "retainage": held, "earned": comp - held,
                      "prev_cert": prev_cert, "due": comp - held - prev_cert}
    app["waiver"]["amount"] = app["claimed"]["due"]


def render(app: dict) -> str:
    out = [f"PAY APPLICATION {app['no']}",
           f"Contract: {CONTRACT} | Period to: {PERIOD_END} | Retainage: {app['retainage_pct']}%",
           "LINES", "no | description | scheduled | previous | this period | stored | completed | balance"]
    for r in app["lines"]:
        c = r.get("completed", data.completed(r["prev"], r["this"], r["stored"]))
        bal = r.get("balance", r["scheduled"] - c)
        out.append(f"{r['no']} | {r['desc']} | {usd(r['scheduled'])} | {usd(r['prev'])} | "
                   f"{usd(r['this'])} | {usd(r['stored'])} | {usd(c)} | {usd(bal)}")
    out += ["CHANGE ORDERS", "id | description | amount | previous | this period"]
    for r in app["cos"]:
        out.append(f"{r['id']} | {r['desc']} | {usd(r['amount'])} | {usd(r['prev'])} | {usd(r['this'])}")
    c = app["claimed"]
    out += ["TOTALS",
            f"Total completed and stored: {usd(c['completed'])}",
            f"Retainage: {usd(c['retainage'])}",
            f"Earned less retainage: {usd(c['earned'])}",
            f"Previous certificates: {usd(c['prev_cert'])}",
            f"Current payment due: {usd(c['due'])}",
            "LIEN WAIVER",
            f"{app['waiver']['kind']} | through {app['waiver']['through']} | "
            f"amount {usd(app['waiver']['amount'])} | signed: {'yes' if app['waiver']['signed'] else 'no'}"]
    return "\n".join(out)


def _line_math(app):
    app["lines"][2]["completed"] = app["lines"][2]["prev"] + app["lines"][2]["this"] - 1_000_00


def _retainage(app):
    app["retainage_pct"] = 5
    _totals(app)
    app["waiver"]["amount"] = app["claimed"]["due"]


def _overbill(app):
    app["lines"][3]["this"] += 40_000_00
    _totals(app)


def _prev_mismatch(app):
    app["lines"][1]["prev"] += 4_500_00
    _totals(app)


def _co_pending(app):
    app["cos"].append({"id": "CO-03", "desc": "Added controls points", "amount": 12_000_00,
                       "prev": 0, "this": 6_000_00})
    _totals(app)


def _co_unknown(app):
    app["cos"].append({"id": "CO-09", "desc": "Fire damper retrofit", "amount": 5_400_00,
                       "prev": 0, "this": 5_400_00})
    _totals(app)


def _co_amount(app):
    app["cos"][1]["amount"] = 9_250_00


def _waiver_amount(app):
    app["waiver"]["amount"] -= 2_000_00


def _waiver_unsigned(app):
    app["waiver"]["signed"] = False


def _waiver_date(app):
    app["waiver"]["through"] = "2026-09-30"


DEFECTS = {
    "LINE_MATH": _line_math, "RETAINAGE": _retainage, "OVERBILL": _overbill,
    "PREV_LINE_MISMATCH": _prev_mismatch, "CO_NOT_APPROVED": _co_pending,
    "CO_UNKNOWN": _co_unknown, "CO_AMOUNT": _co_amount, "WAIVER_AMOUNT": _waiver_amount,
    "WAIVER_UNSIGNED": _waiver_unsigned, "WAIVER_DATE": _waiver_date,
}


def with_defects(names: list[str], wording: dict | None = None) -> dict:
    app = base_app(wording)
    for n in names:
        DEFECTS[n](app)
    return app


SCENARIOS = {
    "clean": {
        "title": "Clean pay application",
        "blurb": "Arithmetic, retainage, change orders and lien waiver all agree with the ERP. Expect: approve.",
        "defects": [], "wording": None,
    },
    "billing": {
        "title": "Billing errors",
        "blurb": "A line total is off by $1,000, retainage is 5% instead of the contract's 10%, "
                 "one line bills past its scheduled value, and previous billing disagrees with the ERP.",
        "defects": ["LINE_MATH", "RETAINAGE", "OVERBILL", "PREV_LINE_MISMATCH"], "wording": None,
    },
    "changes": {
        "title": "Change orders, lien waiver and vague line names",
        "blurb": "Bills a pending and an unknown change order, the waiver is short by $2,000 and "
                 "unsigned, and two lines use wording that fits two budget lines (the model chooses, code checks).",
        "defects": ["CO_NOT_APPROVED", "CO_UNKNOWN", "WAIVER_AMOUNT", "WAIVER_UNSIGNED"],
        "wording": AMBIGUOUS_WORDING,
    },
}


def scenario_text(sid: str) -> str:
    s = SCENARIOS[sid]
    return render(with_defects(s["defects"], s["wording"]))
