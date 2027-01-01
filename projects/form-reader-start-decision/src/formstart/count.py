"""200 made-up pilots with known answers, read by the rule and by one overall average."""

from formstart.data import COUNT_SEEDS, GROUPS, made_up_world, make_cases
from formstart.rule import decide


def overall_average_says_start(today, pilot):
    """The weekly report: average days to ship, over shipped cases, all groups together."""
    def average(cases):
        days = [c.shipped for c in cases if c.shipped is not None]
        return sum(days) / len(days)

    return average(pilot) < average(today)


def count(seeds=COUNT_SEEDS):
    out = dict(pilots=0, harmed=0, harmed_started=0, unharmed=0, unharmed_held=0, too_few=0,
               average_harmed_started=0)
    for seed in seeds:
        world, harmed = made_up_world(seed)
        today, pilot = make_cases(seed, world)
        answers = decide(today, pilot)
        all_start = overall_average_says_start(today, pilot)
        out["pilots"] += 1
        for g in GROUPS:
            out["too_few"] += answers[g] == "tell"
            if harmed[g]:
                out["harmed"] += 1
                out["harmed_started"] += answers[g] == "start"
                out["average_harmed_started"] += all_start
            else:
                out["unharmed"] += 1
                out["unharmed_held"] += answers[g] == "hold"
    return out


if __name__ == "__main__":
    print(count())
