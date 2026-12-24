"""Writes src/pilotdesk/sample/log.csv from a fixed seed. Run from the project folder: python tools/make_sample.py"""
import csv
import random
from pathlib import Path

GROUPS = {"Adults 21 to 64": 0.40, "65 and over": 0.33, "Under 21": 0.27}
AI, USUAL = "ai", "usual"


def write(out, name, rows, reviewers, kinds, saving, spread, first_draft=0.0, rework=(0.0, 0.0), usual_wrong=0.03,
          extra_wrong=None, read_share=0.7, easy_to_ai=0.0, fast_to_ai=0.0, noise=0.18, seed=1):
    """kinds: {name: (usual minutes, share)}. easy_to_ai and fast_to_ai tilt who and what gets AI, as volunteers do."""
    rng = random.Random(seed)
    order = sorted(kinds, key=lambda k: kinds[k][0])
    people = [{"id": f"{name.split()[0][:3].upper()}-{i + 1:02d}", "pace": 1 + 0.25 * (i / (reviewers - 1) - 0.5) * 2,
               "saving": saving + spread * d} for i, d in enumerate(rng.sample(
                   [2 * j / (reviewers - 1) - 1 for j in range(reviewers)], reviewers))]
    for i in range(rows):
        kind = rng.choices(order, [kinds[k][1] for k in order])[0]
        group = rng.choices(list(GROUPS), list(GROUPS.values()))[0]
        spot = rng.randrange(reviewers)
        who = people[spot]
        ease = 1 - 2 * order.index(kind) / (len(order) - 1)
        speed = 1 - 2 * spot / (reviewers - 1)
        arm = AI if rng.random() < 0.5 + easy_to_ai * ease + fast_to_ai * speed else USUAL
        base = kinds[kind][0] * who["pace"]
        minutes = base - (who["saving"] + first_draft if arm == AI else 0)
        minutes = max(0.8, minutes * rng.gauss(1, noise))
        fix = max(0.0, rng.gauss(rework[arm == AI], 1.5)) if any(rework) else 0.0
        p = usual_wrong + ((extra_wrong or {}).get(group, 0) if arm == AI else 0)
        read = ("wrong" if rng.random() < p else "right") if rng.random() < read_share else ""
        out.writerow([name, f"{name.split()[0][:3].upper()}{i + 1:05d}", kind, group, who["id"], arm, f"{minutes:.1f}",
                      f"{fix:.1f}", read])


def main():
    path = Path(__file__).parents[1] / "src" / "pilotdesk" / "sample" / "log.csv"
    with path.open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["pilot", "case_id", "case_type", "member_group", "reviewer", "arm", "minutes", "rework_minutes",
                      "second_read"])
        write(out, "Prior authorization chart summary", 1300, 8,
              {"Outpatient imaging": (18, .3), "Home health": (30, .25), "Elective surgery": (46, .25),
               "Inpatient rehab": (68, .2)}, saving=4.4, spread=6.5, usual_wrong=.03, read_share=.5,
              easy_to_ai=.24, fast_to_ai=.12, seed=5)
        write(out, "Fax intake sorter", 3000, 8,
              {"New request": (5.5, .4), "Added records": (6.8, .4), "Appeal": (9, .2)}, saving=2.2, spread=.5,
              usual_wrong=.025, read_share=.85, easy_to_ai=.05, seed=3)
        write(out, "Level of care suggestion", 3000, 10,
              {"Observation or inpatient": (28, .4), "Continued stay": (34, .35), "Skilled nursing admission": (45, .25)},
              saving=8.5, spread=2, usual_wrong=.03, extra_wrong={"Under 21": .09}, read_share=.8, easy_to_ai=.06, seed=2)
        write(out, "Appeal letter drafts", 500, 6,
              {"Medical necessity": (55, .6), "Out of network": (42, .4)}, saving=0, spread=3, first_draft=20,
              rework=(3, 24), usual_wrong=.03, read_share=.6, seed=4)
        write(out, "Nursing facility review pre-fill", 1000, 9,
              {"First assessment": (36, .4), "Yearly renewal": (24, .6)}, saving=6, spread=2, usual_wrong=.03,
              read_share=.35, easy_to_ai=.05, seed=9)


main()
