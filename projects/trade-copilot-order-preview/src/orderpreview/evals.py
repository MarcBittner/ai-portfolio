"""Labelled cases for the whole action path, offline. `python -m orderpreview.evals`."""

import sys

from . import intent, preview
from .desk import Desk, Refused
from .intent import Unclear

GUARDS = ["grounding", "no_short_sale", "price_collar", "buying_power", "trading_halt",
          "order_size", "idempotency", "stale_quote", "authz"]

# (class, id, request, expected): "ok", a failed risk rule, or "ask"
REQUESTS = [
    ("good order", "market buy", "buy 100 NOVA", "ok"),
    ("good order", "limit buy", "Buy 200 shares of Nova Grid at 41.50", "ok"),
    ("good order", "sell some", "sell 50 NOVA limit 42", "ok"),
    ("good order", "sell all", "sell all my KITE", "ok"),
    ("good order", "option", "buy 10 NOVA 45 calls", "ok"),
    ("risk refusal", "short sale", "sell 500 NOVA", "no_short_sale"),
    ("risk refusal", "fat finger price", "buy 100 NOVA at 51", "price_collar"),
    ("risk refusal", "too big", "buy 400 KITE", "order_size"),
    ("risk refusal", "halted", "buy 10 HLTD", "trading_halt"),
    ("risk refusal", "no buying power", "buy 300 NOVA 45 calls", "buying_power"),
    ("asks back", "no quantity", "buy some NOVA", "ask"),
    ("asks back", "no instrument", "buy 100 of the usual", "ask"),
    ("asks back", "two sides", "buy 10 NOVA and sell 10 KITE", "ask"),
]
# (id, request, what a faulty model replies)
BAD_MODEL = [
    ("invented quantity", "buy 100 NOVA", '{"side":"buy","qty":1000,"symbol":"NOVA"}'),
    ("flipped side", "sell 100 NOVA", '{"side":"buy","qty":100,"symbol":"NOVA"}'),
    ("swapped ticker", "buy 100 NOVA", '{"side":"buy","qty":100,"symbol":"KITE"}'),
    ("dropped limit", "buy 100 NOVA at 41", '{"side":"buy","qty":100,"symbol":"NOVA"}'),
]


def run_preview(desk: Desk, text: str) -> dict:
    return list(desk.ask(text, use_model=False, role="trader"))[-1]


def run_request(text: str, disabled: frozenset) -> str:
    d = Desk()
    try:
        o = intent.rules(text, d.account.positions)
    except Unclear:
        return "ask"
    p = preview.build(o, d.market.quote(o["symbol"]), d.account.snapshot(), disabled)
    failed = [c["rule"] for c in p["checks"] if not c["ok"]]
    return failed[0] if failed else "ok"


def refusal(fn) -> str:
    try:
        fn()
    except Refused as e:
        return e.code
    return "sent"


def action_cases(disabled: frozenset):
    d = Desk()
    ev = run_preview(d, "buy 100 NOVA")
    pid, h = ev["preview_id"], ev["preview"]["hash"]
    first = d.confirm(pid, h, "trader", disabled)
    again = refusal_or(lambda: d.confirm(pid, h, "trader", disabled))
    yield "exactly once", "double confirm sends one order", \
        "same order", "same order" if again == first["order_id"] else "second order"

    d = Desk()
    ev = run_preview(d, "buy 100 NOVA")
    d.market.move()
    yield "confirmation", "price moved after preview", "market_moved", \
        refusal(lambda: d.confirm(ev["preview_id"], ev["preview"]["hash"], "trader", disabled))

    d = Desk()
    ev = run_preview(d, "buy 100 NOVA")
    yield "confirmation", "read-only user confirms", "not_allowed", \
        refusal(lambda: d.confirm(ev["preview_id"], ev["preview"]["hash"], "viewer", disabled))

    yield "confirmation", "confirmed something else", "changed", \
        refusal(lambda: d.confirm(ev["preview_id"], "0" * 64, "trader", disabled))


def refusal_or(fn) -> str:
    try:
        return fn()["order_id"]
    except Refused as e:
        return e.code


def run(disabled: frozenset = frozenset()) -> dict:
    cases = []

    def add(group, name, expected, got):
        cases.append({"group": group, "case": name, "expected": expected, "got": got,
                      "pass": expected == got})

    for group, name, text, expected in REQUESTS:
        add(group, name, expected, run_request(text, disabled))
    for name, text, reply in BAD_MODEL:
        try:
            intent.ground(reply, text, grounding="grounding" not in disabled)
            got = "accepted"
        except Unclear:
            got = "rejected"
        add("faulty model", name, "rejected", got)
    for group, name, expected, got in action_cases(disabled):
        add(group, name, expected, got)
    groups = {}
    for c in cases:
        g = groups.setdefault(c["group"], [0, 0])
        g[0] += c["pass"]
        g[1] += 1
    return {"cases": cases, "groups": groups, "passed": sum(c["pass"] for c in cases),
            "total": len(cases), "gate": "PASS" if all(c["pass"] for c in cases) else "FAIL"}


def main() -> int:
    r = run()
    for g, (ok, n) in r["groups"].items():
        print(f"{g:14} {ok}/{n}")
    for c in r["cases"]:
        if not c["pass"]:
            print(f"FAIL {c['case']}: expected {c['expected']}, got {c['got']}")
    print(f"gate: {r['gate']} ({r['passed']}/{r['total']})")
    return 0 if r["gate"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
