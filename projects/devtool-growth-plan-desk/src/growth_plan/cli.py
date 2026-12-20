"""Print the verdict table and the plan."""

from growth_plan.analysis import channel_table, plan, verdicts
from growth_plan.data import generate


def main() -> None:
    t = verdicts(channel_table(generate()))
    for c in t:
        print(f"{c['channel']:30} won={c['won']:3} cac={c['cac']} {c['verdict']}")
    for w in plan(t):
        print(f"\nWeek {w['week']}: {w['theme']}")
        for a in w["actions"]:
            print("  -", a)
