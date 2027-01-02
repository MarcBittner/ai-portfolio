"""Made-up brands and the record of their last season. The method never imports this file: it holds the truth."""

import csv
import io
import random
from datetime import date, timedelta

from .engine import draws, finishing_day, simulate
from .model import ROLE_NAMES, STEPS, STYLES, Params

FIELDS = ("style", "step", "round", "who", "hours", "arrived", "begun", "left", "sent_back")
# The Monday on which last season's work began.
LAST_SEASON_START = date(2025, 10, 6)


def brand(seed):
    """True working times and waits of one made-up brand."""
    r = random.Random(seed)
    u = r.uniform
    people = {
        "designer": (r.choice([3, 3, 4]), 6.0),
        "head_design": (1, round(u(2.5, 5.0), 1)),
        "tech_designer": (r.choice([2, 2, 3]), 6.0),
        "head_merch": (1, 3.0),
        "head_sales": (1, 3.0),
        "content": (r.choice([2, 2, 3]), round(u(5.5, 7.0), 1)),
        "sales_coord": (1, round(u(4.0, 6.0), 1)),
    }
    work = {
        "mood": {"designer": u(2, 4)},
        "concept": {"designer": u(4, 9)},
        "review": {"head_design": u(0.6, 2.0)},
        "tech": {"tech_designer": u(6, 10)},
        "fit": {"head_design": u(0.6, 1.2), "tech_designer": u(1, 2), "head_merch": u(0.6, 1.2),
                "head_sales": u(0.6, 1.2)},
        "pictures": {"content": u(8.5, 13), "head_design": u(0.3, 0.7)},
        "linesheet": {"sales_coord": u(1.5, 3.5)},
    }
    batch, gap = r.choice([6, 8, 12]), r.choice([3, 4, 5])
    return Params(people=people, work=work, factory_days=u(10, 28), factory_spread=0.2,
                  back={"review": u(0.1, 0.3), "fit": u(0.15, 0.4)}, rework=u(0.35, 0.65),
                  arrivals=[(i // batch) * gap for i in range(STYLES)], noise=0.3, deadline=r.randint(48, 64))


def working_day(index, start=LAST_SEASON_START):
    weeks, day = divmod(int(index), 5)
    return start + timedelta(weeks=weeks, days=day)


def record(p, seed):
    """One season as a brand would have written it down: hours rounded, a few days missing, two styles dropped."""
    r = random.Random(seed * 7919 + 11)
    log = []
    plan = draws(p, r)
    simulate(p, plan, log=log)
    dropped = set(r.sample(range(len(p.arrivals)), 2))
    letters = {role: 0 for role in p.people}
    taken = {role: {} for role in p.people}
    rows = []
    gone_back = {(i, "review") for i, b in enumerate(plan.back) if b["review"] < p.back.get("review", 0)}
    gone_back |= {(i, "fit") for i, b in enumerate(plan.back) if b["fit"] < p.back.get("fit", 0)}
    for i, step, round_, role, hours, arrived, begun, left in sorted(log, key=lambda x: (x[0], x[5], x[6])):
        if i in dropped and STEPS.index(step) > STEPS.index("fit"):
            continue
        who = "Factory"
        if role != "factory":
            # the person of that role who has been free the longest
            busy = taken[role]
            for k in range(p.people[role][0]):
                busy.setdefault(k, 0.0)
            k = min(busy, key=busy.get)
            busy[k] = left
            letters[role] = max(letters[role], k)
            who = f"{ROLE_NAMES[role]} {'ABCDEFGH'[k]}"
        row = {
            "style": f"S{i + 1:02d}", "step": step, "round": round_ + 1, "who": who,
            "hours": "" if role == "factory" else max(0.5, round(hours * 2) / 2),
            "arrived": working_day(arrived).isoformat(), "begun": working_day(begun).isoformat(),
            "left": working_day(max(begun, finishing_day(left) - 1)).isoformat(),
            "sent_back": "yes" if round_ == 0 and (i, step) in gone_back else "no",
        }
        if r.random() < 0.02:
            row[r.choice(["begun", "left", "hours"])] = ""
        rows.append(row)
    rows.sort(key=lambda x: (x["style"], STEPS.index(x["step"]), x["round"], x["who"]))
    return rows


def to_csv(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


# The brand shown on the page: ordinary by construction, see the README.
SHOWN = 7


def shown_brand():
    """The brand on the page, set by hand to ordinary values."""
    people = {"designer": (3, 6.0), "head_design": (1, 4.0), "tech_designer": (2, 6.0), "head_merch": (1, 3.0),
              "head_sales": (1, 3.0), "content": (2, 6.5), "sales_coord": (1, 5.0)}
    work = {"mood": {"designer": 3.0}, "concept": {"designer": 6.0}, "review": {"head_design": 1.0},
            "tech": {"tech_designer": 8.0},
            "fit": {"head_design": 1.0, "tech_designer": 1.5, "head_merch": 1.0, "head_sales": 1.0},
            "pictures": {"content": 10.0, "head_design": 0.5}, "linesheet": {"sales_coord": 2.5}}
    return Params(people=people, work=work, factory_days=15.0, factory_spread=0.2,
                  back={"review": 0.2, "fit": 0.3}, rework=0.5,
                  arrivals=[(i // 8) * 5 for i in range(STYLES)], noise=0.3)


if __name__ == "__main__":
    from pathlib import Path

    (Path(__file__).parent / "data" / "last_season.csv").write_text(to_csv(record(shown_brand(), SHOWN)))
