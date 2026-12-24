"""Find an order of pastes in which no intermediate state breaks a site.

Every state is judged as if all tunnels renegotiated at that moment, because sooner or later they do.
"""

import heapq
import time
from dataclasses import dataclass, field

SEARCH_LIMIT = 40000
SEARCH_SECONDS = 6


@dataclass
class Plan:
    status: str  # complete, partial, none, unproven
    order: list = field(default_factory=list)
    held: list = field(default_factory=list)
    explored: int = 0


class Planner:
    def __init__(self, net, failed=(), limit=SEARCH_LIMIT):
        self.net, self.limit = net, limit
        self.changes = net.changes
        self.index = {c["id"]: i for i, c in enumerate(self.changes)}
        self.failed = {self.index[i] for i in failed}
        self.previous = {}
        last = {}
        for i, c in enumerate(self.changes):
            self.previous[i] = last.get(c["device"])
            last[c["device"]] = i
        floor = net.settings["min_paths"]
        base = {s: net.site_state(s, net.start()) for s in net.sites}
        self.need = {s: 0 if net.option(s, "may_go_dark") else min(floor, base[s].usable) for s in net.sites}
        self.full = {s: base[s].usable for s in net.sites}
        self.leaking = {s for s in net.sites if base[s].leaks}

    def stage(self, mask):
        s = self.net.start()
        for i, c in enumerate(self.changes):
            if mask >> i & 1:
                s[c["device"]] += 1
        return s

    def broken(self, stage):
        """Reasons why nobody may stand in this state."""
        out = []
        for site in self.net.sites:
            st = self.net.site_state(site, stage)
            if st.leaks and site not in self.leaking:
                out.append(f"{site}: {st.leaks[0]}")
            if st.usable < self.need[site]:
                why = next((w for p in st.paths if not p.usable for w in p.why), "no tunnel left")
                left = "no path left" if st.usable == 0 else f"{st.usable} of {self.need[site]} paths left"
                out.append(f"{site} has {left}. {why}")
        return out

    def reachable(self, device, stage):
        d = self.net.devices[device]
        if d.hub or self.net.option(d.site, "console"):
            return True
        st = self.net.site_state(d.site, stage)
        return st.outer_reachable if d.layer == "outer" else st.usable > 0

    def ready(self, i, mask):
        return not mask >> i & 1 and i not in self.failed and \
            (self.previous[i] is None or bool(mask >> self.previous[i] & 1))

    def cost(self, stage):
        dark = reduced = 0
        for s in self.net.sites:
            n = self.net.site_state(s, stage).usable
            dark += n == 0 and self.full[s] > 0
            reduced += 0 < n < self.full[s]
        return dark, reduced

    def search(self, done=()):
        start = sum(1 << self.index[i] for i in done)
        goal = (1 << len(self.changes)) - 1
        best, parent, dist = start, {start: None}, {start: (0, 0)}
        heap = [((0, 0), -start.bit_count(), 0, start)]
        closed, tick, cut = set(), 0, False
        deadline = time.monotonic() + SEARCH_SECONDS
        allowed = goal & ~sum(1 << i for i in self._never())
        while heap:
            d, _, _, mask = heapq.heappop(heap)
            if mask in closed:
                continue
            closed.add(mask)
            if self._rank(mask, d) > self._rank(best, dist[best]):
                best = mask
            if mask == allowed and best == mask:
                break
            if len(closed) >= self.limit or time.monotonic() > deadline:
                cut = True
                break
            stage = self.stage(mask)
            for i, c in enumerate(self.changes):
                nxt = mask | 1 << i
                if not self.ready(i, mask) or nxt in closed or not self.reachable(c["device"], stage):
                    continue
                after = stage | {c["device"]: stage[c["device"]] + 1}
                if self.broken(after):
                    continue
                dark, reduced = self.cost(after)
                nd = (d[0] + dark, d[1] + reduced)
                if nxt not in dist or nd < dist[nxt]:
                    dist[nxt], parent[nxt] = nd, (mask, i)
                    tick += 1
                    heapq.heappush(heap, (nd, -nxt.bit_count(), tick, nxt))
        order, at = [], best
        while parent[at]:
            at, i = parent[at]
            order.append(i)
        order.reverse()
        if best == goal:
            status = "complete"
        elif cut:
            status = "unproven"
        else:
            status = "partial" if self.failed else "none"
        return Plan(status, order, self._held(best), len(closed)), start

    def _rank(self, mask, spent):
        """How good a resting place is. After a failure, sites keeping their paths matters more than finishing."""
        count = (mask.bit_count(), -spent[0], -spent[1])
        if not self.failed:
            return count
        dark, reduced = self.cost(self.stage(mask))
        return (-dark, -reduced, *count)

    def _never(self):
        out = set()
        for i in range(len(self.changes)):
            j = i
            while j is not None:
                if j in self.failed:
                    out.add(i)
                j = self.previous[j]
        return out

    def _held(self, mask):
        stage, out = self.stage(mask), []
        for i, c in enumerate(self.changes):
            if mask >> i & 1:
                continue
            if i in self.failed:
                why = "failed and rolled back"
            elif not self.ready(i, mask):
                why = f"waits for {self.changes[self.previous[i]]['id']} on the same gateway"
            elif not self.reachable(c["device"], stage):
                why = f"{c['device']} cannot be reached in band at that point"
            else:
                after = stage | {c["device"]: stage[c["device"]] + 1}
                why = next(iter(self.broken(after) + self._losses(stage, after)), "not reached within the search limit")
            out.append((i, why))
        return out

    def _losses(self, stage, after):
        out = []
        for s in self.net.sites:
            now, then = self.net.site_state(s, stage), self.net.site_state(s, after)
            if then.usable < now.usable:
                why = next((w for p in then.paths if not p.usable for w in p.why), "")
                out.append(f"{s} would drop from {now.usable} paths to {then.usable}. {why}")
        return out
