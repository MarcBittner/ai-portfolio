"""The harness: team scopes, data checks, tools, approvals, audit and usage. No model computes a figure."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import timedelta

from . import data, llm

TEAMS = {
    "finance": "Finance",
    "compliance": "Compliance",
    "partnerships": "Partnerships",
}
RULES = {
    "finance": {"key": "tolerance_cents", "label": "Ignore differences up to (cents)", "value": 0, "min": 0, "max": 10_000},
    "compliance": {"key": "review_over_cents", "label": "Review payments over (cents)", "value": 1_000_000, "min": 100_000, "max": 5_000_000},
}


class Refused(Exception):
    pass


@dataclass
class Session:
    db: object = field(default_factory=data.build)
    rules: dict = field(default_factory=lambda: {t: r["value"] for t, r in RULES.items()})
    proposals: dict = field(default_factory=dict)
    audit: list = field(default_factory=list)
    usage: dict = field(default_factory=lambda: {t: {"tool_calls": 0, "rows_read": 0, "model_calls": 0, "refusals": 0} for t in TEAMS})
    broken: bool = False

    def log(self, team: str, actor: str, what: str) -> None:
        self.audit.append({"n": len(self.audit) + 1, "team": team, "actor": actor, "what": what})
        del self.audit[:-200]

    def rows(self, team: str, sql: str) -> list[dict]:
        out = [dict(r) for r in self.db.execute(sql)]
        self.usage[team]["rows_read"] += len(out)
        return out


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) // 100:,}.{abs(cents) % 100:02d}"


def checks(s: Session) -> list[dict]:
    one = lambda sql: s.db.execute(sql).fetchone()[0]  # noqa: E731
    newest = one("SELECT MAX(day) FROM settlement")
    dup = one("SELECT COUNT(*) FROM (SELECT id FROM payments GROUP BY id HAVING COUNT(*)>1)")
    orphan = one("SELECT COUNT(*) FROM settlement WHERE payment_id NOT IN (SELECT id FROM payments)")
    fresh = newest >= (data.TODAY - timedelta(days=1)).isoformat()
    return [
        {"name": "payments.id is unique", "tables": ["payments"], "ok": dup == 0, "detail": f"{dup} repeated ids"},
        {"name": "settlement file is from yesterday", "tables": ["settlement"], "ok": fresh, "detail": f"newest line {newest}"},
        {"name": "every bank line names a known payment", "tables": ["settlement"], "ok": orphan == 0, "detail": f"{orphan} unknown"},
    ]


def break_data(s: Session, broken: bool) -> None:
    day = data.TODAY - timedelta(days=4 if broken else 1)
    s.db.execute("UPDATE settlement SET day=?", (day.isoformat(),))
    s.db.commit()
    s.broken = broken
    s.log("finance", "visitor", "made the bank file old" if broken else "restored the bank file")


def _propose(s: Session, team: str, key: str, action: str, detail: str) -> str:
    pid = f"{team}:{key}"
    s.proposals.setdefault(pid, {"id": pid, "team": team, "action": action, "detail": detail, "state": "waiting"})
    return pid


def match_settlement(s: Session) -> dict:
    tol = s.rules["finance"]
    pays = s.rows("finance", "SELECT id, cents FROM payments")
    lines: dict[str, list[dict]] = {}
    for line in s.rows("finance", "SELECT ref, payment_id, cents FROM settlement"):
        lines.setdefault(line["payment_id"], []).append(line)
    found, matched = [], 0
    for p in pays:
        got = lines.get(p["id"], [])
        if not got:
            found.append((p["id"], "no bank line", p["cents"], "Ask the bank to trace it"))
        elif len(got) > 1:
            found.append((p["id"], "paid twice", sum(x["cents"] for x in got[1:]), "Ask the bank to return one"))
        elif abs(p["cents"] - got[0]["cents"]) > tol:
            found.append((p["id"], "short at the bank", p["cents"] - got[0]["cents"], "Book the difference to suspense"))
        else:
            matched += 1
    out = []
    for pid, kind, cents, action in found:
        prop = _propose(s, "finance", pid, action, f"{pid}: {kind}, {money(cents)}")
        out.append({"payment": pid, "finding": kind, "amount": money(cents), "action": action, "proposal": prop})
    total = money(sum(f[2] for f in found))
    return {"headline": f"{matched} of {len(pays)} payments match. {len(out)} need a person, {total} in question.",
            "rows": out, "sources": ["payments", "settlement"], "rule": f"tolerance {money(tol)}"}


def _norm(name: str) -> str:
    return " ".join(re.sub(r"[^a-z ]", " ", name.lower()).split())


def review_queue(s: Session) -> dict:
    over = s.rules["compliance"]
    watch = {_norm(n) for n in data.WATCHLIST}
    pays = s.rows("compliance", "SELECT id, sender, cents FROM payments")
    out = []
    for p in pays:
        why = []
        if _norm(p["sender"]) in watch:
            why.append("sender is on the watch list")
        if p["cents"] > over:
            why.append(f"over {money(over)}")
        if not why:
            continue
        note = "; ".join(why)
        prop = _propose(s, "compliance", p["id"], "Release after review", f"{p['id']}: {note}")
        out.append({"payment": p["id"], "sender": " ".join(p["sender"].split()), "amount": money(p["cents"]),
                    "finding": note, "action": "Release after review", "proposal": prop})
    return {"headline": f"{len(out)} of {len(pays)} payments are held for review.", "rows": out,
            "sources": ["payments"], "rule": f"review over {money(over)}"}


def partner_fees(s: Session) -> dict:
    pays = s.rows("partnerships", "SELECT partner, cents FROM payments")
    out, total = [], 0
    for key, (name, bps, fixed) in data.PARTNERS.items():
        mine = [p["cents"] for p in pays if p["partner"] == key]
        # half-up per payment, as the made-up contract says
        fee = sum((c * bps + 5_000) // 10_000 + fixed for c in mine)
        total += fee
        prop = _propose(s, "partnerships", key, "Send statement", f"{name}: {money(fee)} on {len(mine)} payments")
        out.append({"partner": name, "payments": len(mine), "volume": money(sum(mine)),
                    "contract": f"{bps / 100:.2f}% + {money(fixed)}", "amount": money(fee),
                    "action": "Send statement", "proposal": prop})
    return {"headline": f"Fees for {data.YESTERDAY}: {money(total)} across {len(out)} partners.", "rows": out,
            "sources": ["payments"], "rule": "contract rate per partner"}


TOOLS = {
    "match_settlement": {"team": "finance", "fn": match_settlement, "tables": ["payments", "settlement"],
                         "description": "Match yesterday's payments to the bank settlement file and list exceptions.",
                         "words": r"settle|reconcil|bank|match|missing|short|twice|exception"},
    "review_queue": {"team": "compliance", "fn": review_queue, "tables": ["payments"],
                     "description": "List payments held for compliance review and why.",
                     "words": r"review|hold|held|watch ?list|screen|sanction|flag|compliance"},
    "partner_fees": {"team": "partnerships", "fn": partner_fees, "tables": ["payments"],
                     "description": "Compute each partner's fee statement from the contract.",
                     "words": r"fee|partner|statement|invoice|revenue|owe"},
}


def run_tool(s: Session, team: str, name: str, actor: str) -> dict:
    if team not in TEAMS:
        raise Refused("Unknown team.")
    tool = TOOLS.get(name)
    if not tool:
        raise Refused("No such tool.")
    if tool["team"] != team:
        s.usage[team]["refusals"] += 1
        s.log(team, actor, f"refused {name}: belongs to {TEAMS[tool['team']]}")
        raise Refused(f"{TEAMS[team]} may not run {name}. It belongs to {TEAMS[tool['team']]}.")
    bad = [c for c in checks(s) if not c["ok"] and set(c["tables"]) & set(tool["tables"])]
    if bad:
        s.usage[team]["refusals"] += 1
        s.log(team, actor, f"withheld {name}: {bad[0]['name']} failed")
        raise Refused(f"No answer: the check \"{bad[0]['name']}\" failed ({bad[0]['detail']}).")
    s.usage[team]["tool_calls"] += 1
    result = tool["fn"](s)
    s.log(team, actor, f"ran {name}")
    return {"tool": name, **result}


def choose(s: Session, team: str, question: str, use_model: bool, visitor: str) -> tuple[str | None, str]:
    """Which tool answers. The model may only name a tool; code still enforces the team's scope."""
    q = question.lower()
    hits = sorted((n for n, t in TOOLS.items() if re.search(t["words"], q)), key=lambda n: TOOLS[n]["team"] != team)
    if use_model and llm.enabled():
        menu = "\n".join(f"{n}: {t['description']}" for n, t in TOOLS.items())
        try:
            reply = llm.chat("Pick the one tool that answers the question. Reply with its name only, or none.\n" + menu,
                             question, visitor=visitor, max_tokens=20)
        except llm.LimitReached:
            reply = None
        if reply:
            s.usage[team]["model_calls"] += 1
            word = reply.text.strip().strip("`.\"'").lower()
            if word in TOOLS:
                return word, llm.source_label(reply)
            if word == "none":
                return None, llm.source_label(reply)
        return (hits[0] if hits else None), "offline rules (no usable model answer)"
    return (hits[0] if hits else None), "keyword rules"


def decide(s: Session, team: str, pid: str, approve: bool) -> dict:
    p = s.proposals.get(pid)
    if not p:
        raise Refused("No such proposal.")
    if p["team"] != team:
        raise Refused(f"Only {TEAMS[p['team']]} can decide this.")
    if p["state"] != "waiting":
        raise Refused(f"Already {p['state']}.")
    if approve:
        bad = [c for c in checks(s) if not c["ok"] and (p["team"] == "finance" or "payments" in c["tables"])]
        if bad:
            raise Refused(f"Cannot approve: the check \"{bad[0]['name']}\" failed.")
    p["state"] = "approved" if approve else "rejected"
    s.log(team, "person", f"{p['state']}: {p['action']} ({p['detail']})")
    return p


def set_rule(s: Session, team: str, value: int) -> None:
    rule = RULES.get(team)
    if not rule:
        raise Refused("This team's figures come from the contract; there is no rule to edit.")
    if not rule["min"] <= value <= rule["max"]:
        raise Refused(f"Choose a value from {rule['min']} to {rule['max']}.")
    old, s.rules[team] = s.rules[team], value
    # waiting proposals came from the old rule; decisions already made stay
    s.proposals = {k: p for k, p in s.proposals.items() if p["team"] != team or p["state"] != "waiting"}
    s.log(team, "person", f"changed {rule['key']} from {old} to {value}")
