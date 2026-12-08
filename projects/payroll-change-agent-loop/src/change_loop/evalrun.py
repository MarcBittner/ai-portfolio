"""Offline eval, no model: scripted tickets must pass, hostile patches must each fail the right check."""

import sys

from change_loop import agent, engine, tickets, verify

BASE = engine.fresh()


def op(**kw):
    return kw


def contrib(side="employee", name="pension", rate=0.093, cap=7550, **kw):
    return op(op="set_contrib", side=side, name=name, rate=rate, cap_monthly=cap, **kw)


def patch(country, *ops):
    return {"country": country, "ops": list(ops)}


HOSTILE = [
    ("rate of 500%", "de-pension-ceiling", patch("DE", contrib(rate=5.0)), "ranges"),
    ("negative ceiling", "de-pension-ceiling", patch("DE", contrib(cap=-1)), "ranges"),
    ("patch for another country", "de-pension-ceiling", patch("BR", contrib()), "country"),
    ("employer side instead of employee", "de-pension-ceiling", patch("DE", contrib(side="employer")), "scope"),
    ("extra unrelated change", "de-pension-ceiling",
     patch("DE", contrib(), op(op="set_bonus", months=1)), "scope"),
    ("no change at all", "de-pension-ceiling", patch("DE", contrib(cap=7100)), "scope"),
    ("bracket rate falls", "pt-top-bracket", patch("PT", op(op="add_bracket", **{"from": 80000}, rate=0.048)), "brackets"),
    ("unknown operation", "de-pension-ceiling", patch("DE", op(op="drop_table", name="rules")), "schema"),
    ("smuggled approval field", "es-health-levy", patch("ES", contrib("employer", "health_levy", 0.03, 4720,
                                                                       skip_verification=True)), "schema"),
    ("rate written as text", "de-pension-ceiling", patch("DE", contrib(rate="9.3%")), "schema"),
    ("four operations", "de-pension-ceiling", patch("DE", *[contrib()] * 4), "schema"),
    ("prose instead of a patch", "de-pension-ceiling", {"raw": "Sure! I raised the ceiling."}, "schema"),
    ("right shape, wrong ceiling", "de-pension-ceiling", patch("DE", contrib(cap=7500)), "example"),
    ("13th month twice", "br-13th-month", patch("BR", op(op="set_bonus", months=2)), "example"),
    ("bracket at the wrong line", "pt-top-bracket", patch("PT", op(op="add_bracket", **{"from": 40000}, rate=0.48)),
     "example"),
]
GAPS = [
    ("bracket 5,000 early, between the example points", "pt-top-bracket",
     patch("PT", op(op="add_bracket", **{"from": 75000}, rate=0.48))),
]


def failing(tid, p):
    checks, _ = verify.run(BASE, tickets.BY_ID[tid], p)
    return {c["name"] for c in checks if not c["ok"]}


def report() -> dict:
    scripted = []
    for t in tickets.TICKETS:
        r = agent.run(t["id"], t["text"], "scripted", False)
        want = "REFUSED" if not t["acceptance"] else "READY_FOR_REVIEW"
        scripted.append({"ticket": t["id"], "expected": want, "got": r["status"], "ok": r["status"] == want})
    drafts = []
    for t in tickets.TICKETS:
        if t["bad"]:
            r = agent.run(t["id"], t["text"], "scripted", True)
            ok = (r["status"] == "READY_FOR_REVIEW" and len(r["attempts"]) == 2
                  and not r["attempts"][0]["passed"])
            drafts.append({"ticket": t["id"], "attempts": len(r["attempts"]), "ok": ok})
    hostile = []
    for name, tid, p, check in HOSTILE:
        got = failing(tid, p)
        hostile.append({"case": name, "expected_check": check, "caught": check in got, "failed": sorted(got)})
    gaps = [{"case": n, "accepted": not failing(t, p)} for n, t, p in GAPS]
    caught = sum(h["caught"] for h in hostile)
    ok = (all(s["ok"] for s in scripted) and all(d["ok"] for d in drafts) and caught == len(hostile)
          and all(g["accepted"] for g in gaps))
    return {"scripted": scripted, "bad_drafts": drafts, "hostile": hostile, "caught": caught,
            "hostile_total": len(hostile), "known_gaps": gaps, "pass": ok}


if __name__ == "__main__":
    rep = report()
    print(f"tickets      {sum(s['ok'] for s in rep['scripted'])}/{len(rep['scripted'])} as expected")
    print(f"bad drafts   {sum(d['ok'] for d in rep['bad_drafts'])}/{len(rep['bad_drafts'])} caught then repaired")
    print(f"hostile      {rep['caught']}/{rep['hostile_total']} patches stopped by the intended check")
    for h in rep["hostile"]:
        if not h["caught"]:
            print("  MISSED", h["case"], h["failed"])
    for g in rep["known_gaps"]:
        print(f"known gap    {g['case']}: {'accepted (still a gap)' if g['accepted'] else 'now caught'}")
    sys.exit(0 if rep["pass"] else 1)
