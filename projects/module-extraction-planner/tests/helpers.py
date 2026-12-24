from extraction.log import parse_log
from extraction.plan import parse_plan

PLAN = """
starts_on: 2026-03-02
horizon_weeks: 4
team: {engineers: 2, focus: 1}
modules:
  billing: {owner: Billing pair, tables: [payments, ledger], jobs: []}
  policies: {owner: Policy pair, tables: [policies, terms], jobs: []}
roadmap:
  - {name: Filing, weeks: 4, people: 2, due: 2, fixed: true}
  - {name: Portal, weeks: 4, people: 2, due: 4, fixed: false}
incidents:
  - {changed: policies, broke: billing, days: 10, what: status rename}
rates: {move_module: 1, outbox: 1, people: 1, run_service: 0.5}
"""


def log(*requests):
    """Each request is (entry, [statement or (pack, statement), ...]); one server process each."""
    lines, t = [], 0
    for n, (entry, statements) in enumerate(requests):
        pack0 = None
        for s in statements:
            pack, sql = s if isinstance(s, tuple) else (pack0, s)
            pack0 = pack
            tag = "" if sql in ("BEGIN", "COMMIT", "ROLLBACK") or pack is None else f" /*{entry_tag(entry)},pack:{pack}*/"
            t += 1
            lines.append(f"2026-03-02 09:{t // 600:02d}:{t // 10 % 60:02d}.{t % 10}00 UTC [{100 + n}] LOG:  statement: {sql}{tag}")
    return "\n".join(lines)


def entry_tag(entry):
    if "#" in entry:
        controller, action = entry.split("#")
        return f"action:{action},controller:{controller}"
    return f"job:{entry}"


def parsed(*requests):
    return parse_log(log(*requests))


def plan(text=PLAN):
    return parse_plan(text)


PAY = ("payments#create", [
    ("billing", "BEGIN"),
    ("billing", "INSERT INTO payments (policy_id, cents) VALUES (7, 12000)"),
    ("billing", "UPDATE policies SET paid_months = paid_months + 1 WHERE id = 7"),
    ("billing", "COMMIT"),
])
