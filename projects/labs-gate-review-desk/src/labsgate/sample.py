"""An invented cancer drug maker: nine bets at the gate, and the log their calls left in the gateway."""
import random

from .models import SKILLS

WEEKS_LOGGED = 8


def _p(agent=0, integration=0, validation=0, platform=0):
    return dict(zip(SKILLS, (agent, integration, validation, platform), strict=True))


# usage: kept and reworked cases of real users, active users, share of the busiest one, squad cases (kept, reworked), cost of a case
_BETS = [
    dict(id="submission", name="Submission document check", function="Regulatory affairs", stage="labs", hub="west", asks="transfer",
         bar=80, claimed=93, owner="Head of regulatory operations", value_per_case=105, cases_per_year=26_000, invited=14, in_region_only=True,
         squad=_p(2, 1, 1), needs=_p(40, 24, 36, 10), usage=(247, 29, 12, 0.16, 18, 1, 2.10)),
    dict(id="safety", name="Safety report intake", function="Drug safety", stage="labs", hub="east", asks="transfer",
         bar=80, claimed=91, owner="Head of case processing", value_per_case=39, cases_per_year=41_000, invited=16, in_region_only=True,
         squad=_p(2, 1, 1), needs=_p(36, 26, 32, 10), usage=(265, 38, 13, 0.14, 22, 2, 1.15)),
    dict(id="invoice", name="Supplier invoice coding", function="Finance", stage="product", hub="east", asks="scale",
         bar=85, claimed=94, owner="Head of accounts payable", value_per_case=9, cases_per_year=130_000, invited=20,
         squad=_p(1, 1), needs=_p(14, 30, 0, 10), usage=(341, 29, 15, 0.12, 8, 0, 0.31)),
    dict(id="amendment", name="Protocol amendment drafts", function="Clinical operations", stage="labs", hub="west", asks="transfer",
         bar=70, claimed=88, owner="Head of trial operations", value_per_case=310, cases_per_year=4_200, invited=12,
         squad=_p(2, 1), needs=_p(30, 18, 15, 8), usage=(133, 27, 9, 0.19, 20, 1, 6.40)),
    dict(id="protocols", name="Lab protocol finder", function="Research", stage="labs", hub="east", asks="transfer",
         bar=80, claimed=95, owner="Head of discovery biology", value_per_case=24, cases_per_year=60_000, invited=40,
         missing=["Tracing"], squad=_p(1, 1), needs=_p(14, 10, 0, 8), usage=(296, 26, 21, 0.09, 14, 0, 0.42), unseen=0.41),
    dict(id="contracts", name="Site contract redlines", function="Clinical contracts", stage="labs", hub="west", asks="transfer",
         bar=75, claimed=90, owner="", value_per_case=140, cases_per_year=7_500, invited=11,
         squad=_p(1, 1), needs=_p(16, 12, 0, 6), usage=(88, 21, 8, 0.21, 16, 0, 3.30)),
    dict(id="deviations", name="Batch deviation drafts", function="Manufacturing quality", stage="labs", hub="west", asks="continue",
         bar=80, claimed=92, owner="Head of site quality", value_per_case=420, cases_per_year=1_100, invited=9,
         squad=_p(1, 1, 1), needs=_p(18, 12, 30, 4), usage=(21, 4, 6, 0.28, 31, 2, 5.20)),
    dict(id="medical", name="Medical question answers", function="Medical affairs", stage="labs", hub="east", asks="transfer",
         bar=80, claimed=91, owner="Head of medical information", value_per_case=33, cases_per_year=36_000, invited=15,
         squad=_p(2, 1, 1, 1), needs=_p(22, 12, 24, 8), usage=(97, 51, 10, 0.17, 174, 6, 1.80)),
    dict(id="literature", name="Literature watch", function="Research", stage="product", hub="west", asks="scale",
         bar=75, claimed=89, owner="Head of competitive science", value_per_case=11, cases_per_year=52_000, invited=30,
         squad=_p(2), needs=_p(10, 6, 0, 14), usage=(262, 35, 22, 0.08, 9, 1, 14.20)),
]
HUBS = {"east": _p(1, 2, 1, 1), "west": _p(1, 2, 1, 2)}


def _build():
    rng, bets, rows = random.Random(20), [], []
    for i, raw in enumerate(_BETS):
        b = dict(raw)
        kept, bad, people, top, squad_kept, squad_bad, cost = b.pop("usage")
        unseen = b.pop("unseen", 0)
        users = [f"{b['id'][:3]}-{n:02d}" for n in range(1, people + 1)]
        squad = [f"lab{i + 1}-{n}" for n in range(1, sum(b["squad"].values()) + 1)]
        cases = kept + bad
        busiest = round(top * cases)
        who = [users[0]] * busiest + [users[1 + n % (people - 1)] for n in range(cases - busiest)]
        done = ["kept"] * kept + ["reworked"] * bad
        rng.shuffle(who)
        rng.shuffle(done)
        mine = [(n * WEEKS_LOGGED // cases + 1, p, d) for n, (p, d) in enumerate(zip(who, done, strict=True))]
        own = ["kept"] * squad_kept + ["reworked"] * squad_bad
        mine += [(n * WEEKS_LOGGED // len(own) + 1, squad[n % len(squad)], d) for n, d in enumerate(own)]
        spent = 0.0
        for week, person, result in mine:
            c = round(cost * rng.uniform(0.7, 1.3), 2)
            spent += c
            rows.append((week, b["id"], person, result, c))
        bets.append({**b, "squad_logins": squad, "invoice": round(spent / (1 - unseen))})
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    return bets, "\n".join(["week,bet,person,result,cost_usd", *(f"{w},{b},{p},{d},{c:.2f}" for w, b, p, d, c in rows)])


BETS, LOG = _build()
