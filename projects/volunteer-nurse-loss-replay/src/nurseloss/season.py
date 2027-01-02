"""The season counted by people, and beside it the three office reports added together."""

from collections import Counter
from pathlib import Path

from .journey import SAILING, Reading, read
from .people import Grouped, Pair, group
from .records import OFFICES
from .records import load as load_files
from .replay import CHANGES, medians, replay
from .statuses import MEANING, STEPS, TABLE

DATA = Path(__file__).parent / "data" / "set_b"
MINUTES_A_CHECK = 15  # made up, and said so on the page
OFFICE = {"us": "United States", "uk": "United Kingdom", "nl": "Netherlands"}
STEP_LABEL = {"form": "Applied", "interview": "Interview", "license": "License checked",
              "references": "References in", "dates": "Ready to sail"}
WAIT_FOR = {"form": "the first form", "interview": "the interview", "license": "the license check",
            "references": "their references", "dates": "their sailing dates"}
RANK = {"ready": 3, "waiting": 2, "silent": 1, "gave_up": 0}


def current(unit: list[Reading]) -> list[Reading]:
    """A try that ended before a later one in the same office is replaced by it: the last try counts."""
    return [r for r in unit if not any(
        o is not r and o.record.office == r.record.office and r.gave_up and r.gave_up <= o.record.created
        for o in unit)]


def best(unit: list[Reading]) -> Reading:
    """The file that tells where this nurse stands: ready beats waiting beats silent beats gave up."""
    return max(current(unit), key=lambda r: (RANK[r.outcome], STEPS.index(r.step), r.record.created))


def step_table(places: list[tuple[str, str]]) -> list[dict]:
    """`places` holds each nurse's (step, outcome). Ready nurses have passed every step."""
    rows, came_in = [], len(places)
    for step in STEPS:
        here = Counter(outcome for s, outcome in places if s == step and outcome != "ready")
        went_on = came_in - here.total()
        rows.append({"key": step, "label": STEP_LABEL[step], "came_in": came_in, "went_on": went_on,
                     "gave_up": here["gave_up"], "waiting": here["waiting"], "silent": here["silent"]})
        came_in = went_on
    return rows


def name(r) -> str:
    return f"{r.first} {r.last}"


class Season:
    def __init__(self, folder: Path = DATA):
        records, self.confirmed = load_files(folder)
        readings = [read(r) for r in records]
        self.reading = {r.record.id: r for r in readings}
        self.applications = len(readings)
        self.left_out = [r for r in readings if r.left_out]
        self.counted = [r for r in readings if not r.left_out]
        self.grouped: Grouped = group([r.record for r in self.counted], self.confirmed)
        self.people = [[self.reading[x.id] for x in unit] for unit in self.grouped.units]
        # The office reports: each office removes its own double entries, and no other office's.
        self.files = []
        for office in OFFICES:
            own = group([r.record for r in self.counted if r.record.office == office], self.confirmed)
            self.files += [[self.reading[x.id] for x in unit] for unit in own.units]
        self.medians = {change: medians(self.counted, change) for change in CHANGES}

    def replayed(self, units: list, change: str) -> list[tuple]:
        """For each unit: where it stood, whether it is ready for sure and up to, and in which office."""
        out = []
        for unit in units:
            here = best(unit)
            runs = [(r, replay(r, change, self.medians[change])) for r in current(unit)]
            sure = next((r for r, x in runs if x.sure), None)
            up_to = sure or next((r for r, x in runs if x.up_to), None)
            out.append((here, sure, up_to))
        return out

    def totals(self, units: list, change: str) -> tuple[int, int, int]:
        runs = self.replayed(units, change)
        return (sum(h.outcome == "ready" for h, _, _ in runs), sum(bool(s) for _, s, _ in runs),
                sum(bool(u) for _, _, u in runs))

    def headline(self, steps: list[dict]) -> dict:
        worst = max(steps, key=lambda s: s["gave_up"])
        return {"step": worst["key"], "lost": worst["gave_up"], "came_in": worst["came_in"],
                "text": f"We lose most nurses while they wait for {WAIT_FOR[worst['key']]}: "
                        f"{worst['gave_up']} of {worst['came_in']}."}

    def reports(self) -> dict:
        lost, ready = {s: 0 for s in STEPS}, 0
        for unit in self.files:
            here = best(unit)
            if here.outcome == "ready":
                ready += 1
            else:
                lost[here.step] += 1
        worst = max(lost, key=lost.get)
        return {"worst": worst, "lost": lost, "ready": ready, "counted": len(self.files)}

    def price(self, change: str) -> dict:
        if change == "early_check":
            extra = sum(any("form" in r.ends for r in unit) and not any("interview" in r.ends for r in unit)
                        for unit in self.people)
            hours = round(extra * MINUTES_A_CHECK / 60)
            return {"checks": extra, "text": f"{extra} more license checks, about {hours} hours of staff time "
                    f"(at {MINUTES_A_CHECK} minutes a check, a made-up figure).",
                    "agree": "All three offices. The Dutch office has to agree too: it gives up its own order "
                             "of steps, interview first."}
        if change == "one_form":
            sent = Counter(r.record.office for r in self.counted if r.sent_back)
            return {"checks": 0, "text": f"No extra checks. One reference form has to be written. Last season "
                    f"{sent.total()} files had a reference on another form: Netherlands {sent['nl']}, "
                    f"United Kingdom {sent['uk']}, United States {sent['us']}.",
                    "agree": "All three offices: each gives up its own reference form."}
        if change == "weeks_first":
            early = sum(any("form" in r.ends for r in unit) and not any("references" in r.ends for r in unit)
                        for unit in self.people)
            return {"checks": 0, "text": f"No extra checks. One more question on the first form. {early} nurses "
                    "who sent that form never got their references in, so their free weeks would be asked "
                    "for nothing.",
                    "agree": "The United States and United Kingdom offices. The Dutch office settles dates "
                             "together with references and would change nothing."}
        return {"checks": 0, "text": "", "agree": ""}

    def view(self, change: str) -> dict:
        runs = self.replayed(self.people, change)
        before = step_table([(h.step, h.outcome) for h, _, _ in runs])
        after = step_table([("dates", "ready") if s else (h.step, h.outcome) for h, s, _ in runs])
        ready = sum(h.outcome == "ready" for h, _, _ in runs)
        sure = sum(bool(s) for _, s, _ in runs)
        up_to = sum(bool(u) for _, _, u in runs)
        gain = Counter(s.record.office for h, s, _ in runs if s and h.outcome != "ready")
        file_ready, file_sure, file_up = self.totals(self.files, change)
        worst = self.headline(before)
        reports = self.reports()
        price = self.price(change)
        return {"change": change, "steps": after, "worst": worst,
                "baseline": {"ready": ready, "steps": before}, "sure": sure, "up_to": up_to,
                "gain_by_office": {o: gain[o] for o in OFFICES}, "reports": reports,
                "by_file": file_up - file_ready, "by_file_sure": file_sure - file_ready, "price": price}

    # --- what stands behind a click -------------------------------------------------------------------------

    def if_all_the_same(self) -> dict:
        """The top line again, with every pair that waits for a person counted as one nurse."""
        parent = {r.record.id: r.record.id for r in self.counted}

        def root(x: str) -> str:
            while parent[x] != x:
                x = parent[x]
            return x

        for unit in self.grouped.units:
            for r in unit[1:]:
                parent[root(r.id)] = root(unit[0].id)
        for pair in self.grouped.waiting:
            parent[root(pair.a.id)] = root(pair.b.id)
        units: dict[str, list] = {}
        for r in self.counted:
            units.setdefault(root(r.record.id), []).append(r)
        places = [(best(u).step, best(u).outcome) for u in units.values()]
        return self.headline(step_table(places))

    def pair_row(self, pair: Pair) -> dict:
        def side(r):
            reading = self.reading[r.id]
            return {"name": name(r), "office": OFFICE[r.office], "step": STEP_LABEL[reading.step],
                    "outcome": reading.outcome}

        by, day = pair.confirmed or (None, None)
        return {"a": side(pair.a), "b": side(pair.b), "agree": pair.agree, "differ": pair.differ,
                "confirmed": f"{by}, {day}" if by else ""}

    def details(self) -> dict:
        across = [p for p in self.grouped.joined if p.a.office != p.b.office]
        return {
            "sailing": SAILING.isoformat(), "applications": self.applications, "people": len(self.people),
            "records_counted": len(self.counted),
            "left_out": [{"name": name(r.record), "office": OFFICE[r.record.office], "why": r.left_out,
                          "words": r.unknown} for r in self.left_out],
            "joined": [self.pair_row(p) for p in across],
            "waiting": [self.pair_row(p) for p in self.grouped.waiting],
            "if_all_same": self.if_all_the_same(),
            "table": [{"office": OFFICE[o], "word": w, "means": MEANING[s]} for o in OFFICES
                      for w, s in TABLE[o].items()],
        }


def load(folder: Path = DATA) -> Season:
    return Season(folder)
