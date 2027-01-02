"""Everything the page shows, worked out from the planner. The browser only displays it."""

from splitpicker import plan, usage
from splitpicker.plan import RULES, Planner, hour_words

SETS = ("main", "even")
PLAN_NAMES = {"standard": "Standard", "optimized": "I/O-Optimized"}
TRIAL_FACTORS = (0.8, 1.0, 1.2)
PARTITION_STEP = 5


def dollars(value):
    return f"-${-round(value):,}" if value < 0 else f"${round(value):,}"


def scaled(platform, load, traffic):
    use = {u: {"cpu": [c * load for c in s["cpu"]], "reads": [r * traffic for r in s["reads"]],
               "writes": [w * traffic for w in s["writes"]]} for u, s in platform.use.items()}
    return usage.Platform(platform.clients, use, [v * load for v in platform.server], platform.marked,
                          platform.nobody, platform.nobody_memory, platform.shared_data_gb)


def trials(planner):
    """The answer again with load, and reads and writes, 20 percent lower and higher."""
    first = planner.first_move(planner.best())
    results = []
    for load in TRIAL_FACTORS:
        for traffic in TRIAL_FACTORS:
            other = planner if load == traffic == 1.0 else Planner(scaled(planner.platform, load, traffic))
            results.append((load, traffic, other.first_move(other.best())))
    return first, results


def join(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


class Answers:
    """One prepared set of clients, priced once."""

    def __init__(self, folder):
        self.planner = Planner(usage.load(folder))
        self.best = self.planner.best()
        self.first, self.trial_results = trials(self.planner)

    def name(self, slug):
        return self.planner.client[slug]["name"]

    def _names(self, slugs):
        order = self.planner.slugs
        return [self.name(s) for s in sorted(slugs, key=lambda s: (s != self.first, order.index(s)))]

    def curve(self, slug):
        """Average busy processors by hour of the day, US Eastern."""
        days = [[] for _ in range(24)]
        for h, value in enumerate(self.planner.platform.use[slug]["cpu"]):
            days[(h + self.planner.UTC_OFFSET) % 24].append(value)
        return [round(sum(d) / len(d), 3) for d in days]

    def quiet_hour(self, slug):
        """The quietest hour of the client's own day, in the client's own time."""
        curve = self.curve(slug)
        eastern = curve.index(min(curve))
        return hour_words((eastern + self.planner.client[slug]["hours_from_utc"] - self.planner.UTC_OFFSET) % 24)

    def view(self):
        p = self.planner
        shares = p.shares()
        top = max(max(self.curve(s)) for s in p.slugs)
        return {
            "today": p.today.rounded_total(),
            "curve_top": top,
            "nobody_share": shares[p.platform.nobody],
            "clients": [{
                "slug": s, "name": self.name(s), "curve": self.curve(s),
                "busiest": hour_words(self.curve(s).index(max(self.curve(s)))),
                "share": shares[s],
                "leaves": p.today.rounded_total() - p.split({s}).rounded_total(),
            } for s in p.slugs],
        }

    def headline(self):
        p = self.planner
        today, new = p.today.rounded_total(), self.best.rounded_total()
        largest = p.largest()
        if not self.best.moved:
            dearer = sum(1 for s in p.splits if s.moved and s.total > p.today.total)
            others = len(p.splits) - 1
            why = (f"All {others} other splits cost more." if dearer == others
                   else "No split saves enough to pay for its own move.")
            first = f"Move nobody. {why}"
        else:
            first = (f"Move {join(self._names(self.best.moved))}. "
                     f"The bill falls from {dollars(today)} to {dollars(new)} a month.")
        second = ""
        if largest not in self.best.moved:
            alone = p.split({largest}).rounded_total()
            if alone > today:
                second = f"Moving the largest client, {self.name(largest)}, would raise it to {dollars(alone)}."
            else:
                second = (f"Moving the largest client, {self.name(largest)}, would only bring it to "
                          f"{dollars(alone)}.")
        return first, second

    def trial_line(self):
        same = sum(1 for *_, f in self.trial_results if f == self.first)
        tried = "Tried again with load, and reads and writes, 20% lower and higher: "
        line = tried + (f"{self.name(self.first)} stays first in {same} of {len(self.trial_results)} trials"
                        if self.first else f"the answer stays nobody in {same} of {len(self.trial_results)} trials")
        others = {}
        for load, traffic, f in self.trial_results:
            if f != self.first:
                others.setdefault(f, []).append(
                    f"load {_change(load)}, reads and writes {_change(traffic)}")
        if not others:
            return line + ".", []
        notes = [f"With {'; with '.join(cases)}: {self.name(f) + ' comes first' if f else 'moving nobody is best'}."
                 for f, cases in others.items()]
        return line + ".", notes

    def answer(self):
        first, second = self.headline()
        line, notes = self.trial_line()
        p = self.planner
        return {
            "headline": first, "second": second,
            "count": f"We priced all {len(p.splits)} splits. {p.cheaper_than_today() or 'None'} "
                     f"{'are' if p.cheaper_than_today() else 'is'} cheaper than today.",
            "trials": line, "trial_notes": notes, "best": sorted(self.best.moved),
        }

    def _database(self, option):
        n = RULES["servers_per_database"]
        if option.way == "fixed":
            return f"{n} x {option.size} ({int(option.processors)} processors, {int(option.gib)} GiB)"
        return f"{n} x serverless, billed by the hour for what it uses"

    def lines(self, split):
        amounts = split.rounded_lines()
        shared = f"{self._database(split.shared)}, {PLAN_NAMES[split.shared.plan]}"
        rows = [("Shared database: servers", shared, amounts["shared_servers"]),
                ("Shared database: storage", f"{split.shared.stored_gb:,.0f} GB", amounts["shared_storage"]),
                ("Shared database: reads and writes", "", amounts["shared_traffic"])]
        if split.own:
            own = "; ".join(f"{self.name(s)}: {self._database(o)}, {PLAN_NAMES[o.plan]}" for s, o in split.own.items())
            rows += [("Own databases: servers", own, amounts["own_servers"]),
                     ("Own databases: storage", "", amounts["own_storage"]),
                     ("Own databases: reads and writes", "", amounts["own_traffic"]),
                     ("Work for further databases",
                      f"{len(split.own)} x ${RULES['work_per_further_database_month']}, our assumption",
                      amounts["work"])]
        return [{"what": w, "detail": d, "amount": a} for w, d, a in rows]

    def money(self, moved):
        p = self.planner
        split = p.split(moved)
        today = p.today.rounded_total()
        out = {"moved": sorted(split.moved), "total": split.rounded_total(), "lines": self.lines(split),
               "one_time": round(p.one_time(split.moved)), "first_month": today + round(p.one_time(split.moved)),
               "weeks": p.weeks_to_earn_back(split.moved), "today_lines": self.lines(p.today)}
        out["storage_note"] = ""
        if split.moved:
            kept = p.split(split.moved, rows="deleted").rounded_total() - split.rounded_total()
            out["storage_note"] = (
                f"Storage saving counts only from step {PARTITION_STEP} of the plan, drop the partition. "
                f"If the rows are only deleted, {dollars(kept)} a month stays on the bill.")
        return out

    def split(self, moved, tapped=None):
        out = self.money(moved)
        out["sentence"] = self.planner.why(frozenset(moved) ^ {tapped}, tapped) if tapped else ""
        return out


def _change(factor):
    return "as measured" if factor == 1 else f"{abs(factor - 1):.0%} {'higher' if factor > 1 else 'lower'}"


def load_all(data=plan.HERE / "data"):
    return {name: Answers(data / name) for name in SETS}
