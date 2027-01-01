"""Expected loss of every mix of defenses that fits the weeks.

A threat only feels the defenses that act on it, so each threat gets a small table (one row per combination of
those defenses, one column per draw) and a mix's loss is the sum of one row from each table. Nothing is estimated.
"""

import zlib

import numpy as np

# Hidden instructions are never solved: whatever the file says, this share of attacks still gets through.
FLOOR = 0.05
BLOCK = 256
Z90 = 1.6448536269514722


class Engine:
    def __init__(self, data: dict, shares: dict | None = None, drawn: dict | None = None):
        """`shares` replaces the drawn values of chosen effects, for "what if that figure were different".
        `drawn` reuses the draws of another engine on the same data."""
        self.data = data
        self.draws = data["draws"]
        self.items = data["items"]
        self.names = [r["id"] for r in self.items]
        self.bit = {name: 1 << i for i, name in enumerate(self.names)}
        self.item = {r["id"]: r for r in self.items}
        self.threats = {t["id"]: t for t in data["threats"]}
        self.replaced = shares or {}
        self._cache: dict = {} if drawn is None else drawn
        mixes = np.arange(1 << len(self.items))
        weeks = np.zeros(len(mixes), dtype=int)
        ok = np.ones(len(mixes), dtype=bool)
        for i, row in enumerate(self.items):
            have = (mixes >> i) & 1
            weeks += have * row["weeks"]
            if row.get("needs"):
                ok &= (have == 0) | ((mixes & self.bit[row["needs"]]) != 0)
        self.mix_weeks = weeks
        self.feasible = mixes[ok & (weeks <= data["weeks_available"])]
        self.relevant = {t: [n for n in self.names if any(e["threat"] == t for e in self.item[n]["effects"])]
                         for t in self.threats}
        self.tables = {t: self._table(t) for t in self.threats}
        self.means = np.zeros(len(mixes))
        for t in self.threats:
            self.means += self.tables[t].mean(axis=1)[self._rows(t, mixes)]

    # drawn inputs ---------------------------------------------------------

    def _rng(self, key: str):
        return np.random.default_rng([self.data["seed"], zlib.crc32(key.encode())])

    def _spread(self, key: str, low: float, high: float) -> np.ndarray:
        """Lognormal with low and high as its 5th and 95th percentile."""
        mu, sigma = (np.log(low) + np.log(high)) / 2, (np.log(high) - np.log(low)) / (2 * Z90)
        return np.exp(mu + sigma * self._rng(key).standard_normal(self.draws))

    def often(self, threat: str) -> np.ndarray:
        return self._once(("often", threat), lambda: self._spread(f"{threat}/often", *self.threats[threat]["per_year"]))

    def size(self, threat: str) -> np.ndarray:
        return self._once(("size", threat), lambda: self._spread(f"{threat}/size", *self.threats[threat]["loss"]))

    @staticmethod
    def key(owner: str, effect: dict) -> str:
        side = "stops" if "stops" in effect else "smaller"
        return f"{owner}/{effect['threat']}/{effect['step']}/{effect['kind']}/{side}"

    def share(self, owner: str, effect: dict) -> np.ndarray:
        key = self.key(owner, effect)
        if key in self.replaced:
            return self.replaced[key]

        def draw():
            result = effect.get("stops") or effect["smaller"]
            if "tested" in result:
                stopped, tries = result["tested"]
                return self._rng(key).beta(stopped + 1, tries - stopped + 1, self.draws)
            return self._rng(key).uniform(0, result["seller"] / 100, self.draws)

        return self._once(("share", key), draw)

    def _once(self, key, make):
        if key not in self._cache:
            self._cache[key] = make()
        return self._cache[key]

    # one threat -----------------------------------------------------------

    def effects(self, threat: str, chosen) -> list:
        rows = self.data["today"] + [r for r in self.items if r["id"] in chosen]
        return [(r["id"], e) for r in rows for e in r["effects"] if e["threat"] == threat]

    def _factors(self, threat: str, chosen) -> tuple[np.ndarray, np.ndarray]:
        best: dict = {}
        for owner, effect in self.effects(threat, chosen):
            side = "stops" if "stops" in effect else "smaller"
            key = (side, effect["step"] if side == "stops" else None, effect["kind"])
            shares = self.share(owner, effect)
            if key not in best or shares.mean() > best[key].mean():
                best[key] = shares
        through, part = np.ones(self.draws), np.ones(self.draws)
        for (side, _, _), shares in best.items():
            if side == "stops":
                through *= 1 - shares
            else:
                part *= 1 - shares
        if self.threats[threat]["never_zero"]:
            through = np.maximum(through, FLOOR)
        return through, part

    def through(self, threat: str, chosen) -> np.ndarray:
        return self._factors(threat, chosen)[0]

    def threat_draws(self, threat: str, chosen) -> np.ndarray:
        through, part = self._factors(threat, chosen)
        return self.often(threat) * self.size(threat) * through * part

    def _table(self, threat: str) -> np.ndarray:
        names = self.relevant[threat]
        return np.array([self.threat_draws(threat, {n for i, n in enumerate(names) if row >> i & 1})
                         for row in range(1 << len(names))])

    def _rows(self, threat: str, mixes: np.ndarray) -> np.ndarray:
        rows = np.zeros_like(mixes)
        for i, name in enumerate(self.relevant[threat]):
            rows |= ((mixes & self.bit[name]) != 0).astype(mixes.dtype) << i
        return rows

    # mixes ----------------------------------------------------------------

    def mask(self, chosen) -> int:
        return sum(self.bit[n] for n in chosen)

    def ids(self, mix: int) -> set[str]:
        return {n for n in self.names if mix & self.bit[n]}

    def weeks(self, chosen) -> int:
        return sum(self.item[n]["weeks"] for n in chosen)

    def loss(self, chosen) -> float:
        return float(self.means[self.mask(chosen)])

    def threat_loss(self, threat: str, chosen) -> float:
        return float(self.threat_draws(threat, chosen).mean())

    def lowest(self, mixes: np.ndarray) -> int:
        """Lowest expected loss; equal losses go to fewer weeks."""
        order = np.lexsort((mixes, self.mix_weeks[mixes], np.round(self.means[mixes], 9)))
        return int(mixes[order[0]])

    def best(self, first: str | None = None) -> set[str]:
        mixes = self.feasible
        if first:
            mixes = mixes[(mixes & self.bit[first]) != 0]
        return self.ids(self.lowest(mixes))

    def runner_up(self, chosen) -> set[str] | None:
        """The best mix that is a different choice, not merely the chosen one with something left out or added."""
        mine = self.mask(chosen)
        mixes = self.feasible
        other = mixes[((mixes & mine) != mine) & ((mixes | mine) != mine)]
        return self.ids(self.lowest(other)) if len(other) else None

    def with_needed(self, name: str) -> set[str]:
        out = set()
        while name:
            out.add(name)
            name = self.item[name].get("needs")
        return out

    def ranking(self) -> set[str]:
        """The way in common use: each item judged alone by loss removed per week, then take what fits."""
        nothing = self.loss(set())
        ratios = []
        for name in self.names:
            bundle = self.with_needed(name)
            ratios.append(((nothing - self.loss(bundle)) / self.weeks(bundle), name))
        chosen: set[str] = set()
        for ratio, name in sorted(ratios, key=lambda r: (-r[0], r[1])):
            more = chosen | self.with_needed(name)
            if ratio > 1e-12 and self.weeks(more) <= self.data["weeks_available"]:
                chosen = more
        return chosen

    def still_best(self, chosen, rival) -> tuple[int, int]:
        """In how many draws no mix that fits does better, and in how many the chosen one beats the rival."""
        mixes = self.feasible
        lowest = np.full(self.draws, np.inf)
        rows = {t: self._rows(t, mixes) for t in self.threats}
        for start in range(0, len(mixes), BLOCK):
            block = sum(self.tables[t][rows[t][start:start + BLOCK]] for t in self.threats)
            lowest = np.minimum(lowest, block.min(axis=0))
        mine = self.draws_of(chosen)
        beats = int((mine <= self.draws_of(rival)).sum()) if rival is not None else self.draws
        return int((mine <= lowest + 1e-12).sum()), beats

    def draws_of(self, chosen) -> np.ndarray:
        mix = np.array([self.mask(chosen)])
        return sum(self.tables[t][self._rows(t, mix)[0]] for t in self.threats)
