"""The limits, the four ways to run a database, and every way to split the clients."""

import json
import math
from dataclasses import dataclass
from operator import add
from pathlib import Path

from splitpicker.usage import Platform

HERE = Path(__file__).parent
PRICES = json.loads((HERE / "prices.json").read_text())
RULES = json.loads((HERE / "rules.json").read_text())
MONTH = RULES["hours_per_month"]
TINY = 1e-9


def peak_of_sum(series, marked=frozenset()):
    """The busiest hour of clients that share a server: added up hour by hour, never peak by peak."""
    return max(sum(values) for h, values in enumerate(zip(*series, strict=True)) if h not in marked)


def smallest_size(processors, memory_gib):
    for size in PRICES["sizes"]:
        if (processors <= RULES["busiest_hour_processor_limit"] * size["processors"] + TINY
                and memory_gib <= RULES["memory_limit"] * size["gib"] + TINY):
            return size
    return None


def _half_up(value):
    return math.ceil(value * 2 - 1e-6) / 2


def units(cpu, memory_gib):
    """Serverless capacity units billed in each hour. The smallest size also has to hold the data in daily use."""
    floor = max(RULES["smallest_capacity"],
                _half_up(memory_gib / (RULES["memory_limit"] * RULES["gib_per_capacity_unit"])))
    per_processor = RULES["capacity_units_per_processor"] / RULES["busiest_hour_processor_limit"]
    return [max(floor, _half_up(c * per_processor)) for c in cpu]


@dataclass(frozen=True)
class Option:
    way: str  # "fixed" or "serverless"
    plan: str  # "standard" or "optimized"
    size: str | None
    processors: float  # of the size, or needed in the busiest hour when serverless
    gib: float
    peak: float
    peak_hour: int  # index into the month
    servers: float
    storage: float
    traffic: float
    stored_gb: float

    @property
    def total(self):
        return self.servers + self.storage + self.traffic


def price_database(cpu, memory_gib, stored_gb, reads, writes, marked=frozenset()):
    """The cheapest allowed way. reads and writes are a month's total; cpu is per hour."""
    peak, peak_hour = max((c, -h) for h, c in enumerate(cpu) if h not in marked)
    billed = units(cpu, memory_gib)
    size = smallest_size(peak, memory_gib)
    options = []
    for plan in ("standard", "optimized"):
        rest = {
            "storage": stored_gb * PRICES["storage_gb_month"][plan],
            "traffic": (reads + writes) / 1e6 * PRICES["million_reads_writes"][plan],
            "stored_gb": stored_gb, "peak": peak, "peak_hour": -peak_hour,
        }
        n = RULES["servers_per_database"]
        if size:
            options.append(Option("fixed", plan, size["name"], size["processors"], size["gib"],
                                  servers=n * size["hour"][plan] * MONTH, **rest))
        if max(billed) <= RULES["largest_capacity"]:
            # The standby in tier 0 or 1 follows the size of the first server, so both are billed alike.
            month_units = sum(billed) / len(billed) * MONTH
            options.append(Option("serverless", plan, None, peak, memory_gib,
                                  servers=n * month_units * PRICES["serverless_unit_hour"][plan], **rest))
    if not options:
        raise ValueError("no size holds this load")
    return min(options, key=lambda o: o.total)


LINES = ("shared_servers", "shared_storage", "shared_traffic", "own_servers", "own_storage", "own_traffic", "work")


@dataclass(frozen=True)
class Split:
    moved: frozenset
    shared: Option
    own: dict

    def lines(self):
        own = self.own.values()
        return dict(zip(LINES, (
            self.shared.servers, self.shared.storage, self.shared.traffic,
            sum(o.servers for o in own), sum(o.storage for o in own), sum(o.traffic for o in own),
            RULES["work_per_further_database_month"] * len(self.own)), strict=True))

    @property
    def total(self):
        return sum(self.lines().values())

    def rounded_lines(self):
        return {k: round(v) for k, v in self.lines().items()}

    def rounded_total(self):
        """The sum of the lines as shown, so that the page always adds up."""
        return sum(self.rounded_lines().values())


def hour_words(hour_of_day):
    return f"{hour_of_day % 12 or 12} {'AM' if hour_of_day % 24 < 12 else 'PM'}"


class Planner:
    UTC_OFFSET = -5  # the page shows every time in US Eastern; the month has no clock change

    def __init__(self, platform: Platform):
        self.platform = platform
        self.slugs = [c["slug"] for c in platform.clients]
        self.client = {c["slug"]: c for c in platform.clients}
        hours = len(platform.server)
        self.scale = MONTH / hours
        use = platform.use
        cpu = [use[platform.nobody]["cpu"]]
        for mask in range(1, 2 ** len(self.slugs)):
            low = (mask & -mask).bit_length() - 1
            if len(cpu) != mask:
                raise AssertionError
            cpu.append(list(map(add, cpu[mask & (mask - 1)], use[self.slugs[low]]["cpu"])))
        self._shared = [self._shared_price(mask, cpu[mask]) for mask in range(len(cpu))]
        self._own = {s: self._price([s], use[s]["cpu"], self.client[s]["memory_gib"], self.client[s]["stored_gb"])
                     for s in self.slugs}
        everyone = len(cpu) - 1
        self.today = self.split(frozenset())
        self.splits = [self.split(self._names(everyone ^ mask)) for mask in range(len(cpu))]

    def _names(self, mask):
        return frozenset(s for i, s in enumerate(self.slugs) if mask >> i & 1)

    def _traffic(self, users, key):
        return sum(sum(self.platform.use[u][key]) for u in users) * self.scale

    def _price(self, users, cpu, memory, stored):
        return price_database(cpu, memory, stored, self._traffic(users, "reads"), self._traffic(users, "writes"),
                              self.platform.marked)

    def _shared_price(self, mask, cpu, extra_gb=0):
        """mask says which clients are still in the shared database."""
        stay = self._names(mask)
        p = self.platform
        memory = p.nobody_memory + sum(self.client[s]["memory_gib"] for s in stay)
        stored = p.shared_data_gb + sum(self.client[s]["stored_gb"] for s in stay) + extra_gb
        return self._price([*stay, p.nobody], cpu, memory, stored)

    def split(self, moved, rows="dropped"):
        """rows="deleted": the moved rows were only deleted, so the shared storage bill has not fallen."""
        moved = frozenset(moved)
        mask = sum(1 << i for i, s in enumerate(self.slugs) if s not in moved)
        shared = self._shared[mask]
        if rows == "deleted" and moved:
            users = [*self._names(mask), self.platform.nobody]
            cpu = [sum(v) for v in zip(*(self.platform.use[u]["cpu"] for u in users), strict=True)]
            shared = self._shared_price(mask, cpu, extra_gb=sum(self.client[s]["stored_gb"] for s in moved))
        return Split(moved, shared, {s: self._own[s] for s in self.slugs if s in moved})

    def cheaper_than_today(self):
        return sum(1 for s in self.splits if s.total < self.today.total - TINY)

    def one_time(self, moved):
        """What the move costs before it saves: a month side by side, a copy for the trial, the old rows kept."""
        after = self.split(moved)
        if not after.moved:
            return 0.0
        side_by_side = sum(o.total for o in after.own.values()) + after.lines()["work"]
        trial = self.today.shared.servers / RULES["servers_per_database"] * RULES["trial_copy_hours"] / MONTH
        old_gb = sum(self.client[s]["stored_gb"] for s in after.moved)
        old_rows = old_gb * PRICES["storage_gb_month"][after.shared.plan] * RULES["old_rows_kept_days"] * 24 / MONTH
        return side_by_side + trial + old_rows

    def weeks_to_earn_back(self, moved):
        saved = self.today.rounded_total() - self.split(moved).rounded_total()
        if saved <= 0:
            return None
        return math.ceil(self.one_time(moved) / (saved * 12 / 52))

    def best(self):
        """The cheapest split that earns its one-time sum back in time; staying as today always qualifies."""
        for s in sorted(self.splits, key=lambda s: (s.total, len(s.moved))):
            if not s.moved:
                return s
            if self.one_time(s.moved) <= RULES["payback_limit_months"] * (self.today.total - s.total):
                return s
        raise AssertionError("today's split is always in the list")

    def first_move(self, split):
        """Of the clients a split moves, the one that saves most on its own."""
        if not split.moved:
            return None
        return min(sorted(split.moved), key=lambda s: self.split({s}).total)

    def shares(self):
        """Today's bill by user: servers by processor time, storage by data held, reads and writes by count."""
        p, today = self.platform, self.today.shared
        users = [*self.slugs, p.nobody]
        cpu = {u: sum(p.use[u]["cpu"]) for u in users}
        io = {u: sum(p.use[u]["reads"]) + sum(p.use[u]["writes"]) for u in users}
        gb = {u: self.client[u]["stored_gb"] if u in self.client else p.shared_data_gb for u in users}
        exact = {u: today.servers * cpu[u] / sum(cpu.values()) + today.storage * gb[u] / sum(gb.values())
                 + today.traffic * io[u] / sum(io.values()) for u in users}
        out = {u: math.floor(v) for u, v in exact.items()}
        short = self.today.rounded_total() - sum(out.values())
        order = sorted(users, key=lambda u: exact[u] - out[u], reverse=True)
        for i in range(short):
            out[order[i % len(order)]] += 1
        return out

    def largest(self):
        shares = self.shares()
        return max(self.slugs, key=shares.get)

    def peak_words(self, option):
        return hour_words((option.peak_hour + self.UTC_OFFSET) % 24)

    def why(self, moved_before, slug):
        """One sentence on what tapping this client did to the shared database."""
        before = self.split(moved_before)
        leaving = slug not in before.moved
        after = self.split(before.moved ^ {slug})
        a, b = before.shared, after.shared
        name = self.client[slug]["name"]
        changed_plan = a.plan != b.plan
        cheaper_plan = {"standard": "the storage plan that charges for each read and write",
                        "optimized": "the storage plan with dearer servers and no charge for reads and writes"}[b.plan]
        tail = f" and changes to {cheaper_plan}" if changed_plan else ""
        if a.way == "serverless" or b.way == "serverless":
            if a.way != b.way:
                how = "billed for what it uses each hour" if b.way == "serverless" else "run on a fixed size"
                return f"The shared database is now cheapest {how}{tail}."
            direction = "less" if leaving else "more"
            return f"The shared database is billed for what it uses, so it pays for {direction} each hour{tail}."
        if a.size == b.size:
            # Name the limit that holds the size up: the busiest hour, or else the data in daily use.
            by_peak = smallest_size(b.peak, 0)["name"] == b.size
            when = f"at {self.peak_words(b)}" if by_peak else "to hold its data in daily use"
            if changed_plan:
                return f"The shared database still needs the same size {when}, but changes to {cheaper_plan}."
            if leaving:
                return (f"The shared database still needs the same size {when}, so nothing is saved on its servers, "
                        f"and {name}'s own database comes on top.")
            return f"The shared database takes {name} back without a larger size, so its servers cost the same."
        if b.processors < a.processors or b.gib < a.gib:
            return (f"The shared database drops to a smaller server: {b.processors} processors instead of "
                    f"{a.processors}{tail}.")
        return (f"The shared database needs a larger server: {b.processors} processors instead of "
                f"{a.processors}{tail}.")
