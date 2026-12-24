"""The listing pipeline: feed, listing store, search index and page cache.

The same handlers make the sample log, run the repairs and replay a log with code changes switched on.
"""
import heapq
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from statistics import median

from .log import Line

WRITE = """INSERT INTO {table} (home, ver, status, price) VALUES (?, ?, ?, ?)
ON CONFLICT (home) DO UPDATE SET ver = excluded.ver, status = excluded.status, price = excluded.price"""
WRITE_IF_NEWER = WRITE + "\nWHERE excluded.ver > {table}.ver"
RETRY_AFTER_MS = 30_000
SHORT_TTL_S = 60
DEFAULT_TTL_S = 1800
TABLES = {"store.write": "listings", "index.write": "search_index"}


@dataclass(slots=True)
class Copy:
    ver: int
    status: str | None
    price: float | None
    until: int


@dataclass(slots=True)
class Delivery:
    """One arrival of a feed message, with the delays and failures the log shows for it. None: it never happened."""
    line: Line
    store_ms: int | None = None
    store_failed: str | None = None
    index_ms: int | None = None
    index_failed: str | None = None
    evict_ms: int | None = None
    evict_failed: str | None = None


@dataclass(slots=True)
class Schedule:
    known: list[Line] = field(default_factory=list)  # checkpoints and what the feed published
    deliveries: list[Delivery] = field(default_factory=list)
    views: list[tuple[int, str, int | None]] = field(default_factory=list)  # time, home, read-to-save delay
    ttl_s: int = DEFAULT_TTL_S
    end: int = 0


class Pipeline:
    def __init__(self, changes=()):
        self.changes = frozenset(changes)
        self.db = sqlite3.connect(":memory:", isolation_level=None)
        for table in TABLES.values():
            self.db.execute(f"CREATE TABLE {table} (home TEXT PRIMARY KEY, ver INTEGER, status TEXT, price REAL)")
        self.cache: dict[str, Copy] = {}
        self.evicted_at_ver: dict[str, int] = {}
        self.lines: list[Line] = []

    def close(self) -> None:
        self.db.close()

    def row(self, table: str, home: str) -> tuple | None:
        return self.db.execute(f"SELECT ver, status, price FROM {table} WHERE home = ?", (home,)).fetchone()

    def emit(self, *args, **kw) -> Line:
        line = Line(*args, **kw)
        self.lines.append(line)
        return line

    def write(self, kind: str, t: int, home: str, value: tuple, msg: str, failed: str | None = None,
              guard: bool | None = None) -> bool:
        """Write one version to the store or the index. True when the row was written."""
        ver, status, price = value
        if failed:
            self.emit(t, kind, home, ver, msg=msg, result="error", error=failed)
            return False
        guard = "version_check" in self.changes if guard is None else guard
        sql = (WRITE_IF_NEWER if guard else WRITE).format(table=TABLES[kind])
        written = self.db.execute(sql, (home, ver, status, price)).rowcount > 0
        self.emit(t, kind, home, ver, status, price, msg, "ok" if written else "skipped")
        return written

    def evict(self, t: int, home: str, ver: int, msg: str, failed: str | None = None) -> bool:
        self.emit(t, "page.evict", home, ver, msg=msg, result="error" if failed else "ok", error=failed)
        if failed:
            return False
        self.cache.pop(home, None)
        self.evicted_at_ver[home] = max(ver, self.evicted_at_ver.get(home, 0))
        return True

    def live_copy(self, t: int, home: str) -> Copy | None:
        copy = self.cache.get(home)
        return copy if copy and copy.until > t else None

    def fill(self, t: int, home: str, value: tuple, ms: int, ttl_s: int) -> None:
        refused = "fill_check" in self.changes and value[0] < self.evicted_at_ver.get(home, 0)
        self.emit(t, "page.fill", home, value[0], ms=ms, ttl_s=ttl_s, result="skipped" if refused else "ok")
        if not refused:
            self.cache[home] = Copy(*value, t + ttl_s * 1000)

    @classmethod
    def restore(cls, lines: list[Line]) -> "Pipeline":
        """Rebuild what each part held at the end of a log."""
        p = cls()
        by_msg, by_ver = {}, {}
        for x in lines:
            if x.status is not None:
                by_ver[x.home, x.ver] = (x.ver, x.status, x.price)
            if x.kind == "feed.received":
                by_msg[x.home, x.msg, x.ver] = (x.ver, x.status, x.price)
            if x.result != "ok":
                continue
            value = by_msg.get((x.home, x.msg, x.ver)) or by_ver.get((x.home, x.ver)) or (x.ver, None, None)
            if x.kind in ("store.checkpoint", "store.write", "index.write"):
                for table in ("listings", "search_index") if x.kind == "store.checkpoint" else (TABLES[x.kind],):
                    p.db.execute(WRITE.format(table=table), (x.home, *value))
            elif x.kind == "page.evict":
                p.evict(x.t, x.home, x.ver, x.msg)
            elif x.kind == "page.fill" or (x.kind == "page.hit" and not p.live_copy(x.t, x.home)):
                p.cache[x.home] = Copy(*value, x.t + (x.ttl_s or DEFAULT_TTL_S) * 1000)
        p.lines = []
        return p


def schedule_from(lines: list[Line]) -> Schedule:
    """What came from outside (messages, views, delays, failures), without what the pipeline made of it."""
    s = Schedule(end=lines[-1].t if lines else 0)
    writes = defaultdict(list)
    for x in lines:
        if x.kind in ("store.write", "index.write", "page.evict"):
            writes[x.kind, x.home, x.msg].append(x)
    seen: dict[tuple, int] = defaultdict(int)
    ttls = []
    for x in lines:
        if x.kind in ("store.checkpoint", "feed.published"):
            s.known.append(x)
        elif x.kind == "feed.received":
            nth = seen[x.home, x.msg]
            seen[x.home, x.msg] += 1

            def step(kind, x=x, nth=nth):
                found = writes[kind, x.home, x.msg]
                return found[nth] if nth < len(found) else None

            d = Delivery(x)
            if store := step("store.write"):
                d.store_ms = max(0, store.t - x.t)
                d.store_failed = (store.error or "error") if store.result == "error" else None
                if index := step("index.write"):
                    d.index_ms = max(0, index.t - store.t)
                    d.index_failed = (index.error or "error") if index.result == "error" else None
                if evict := step("page.evict"):
                    d.evict_ms = max(0, evict.t - store.t)
                    d.evict_failed = (evict.error or "error") if evict.result == "error" else None
            s.deliveries.append(d)
        elif x.kind == "page.hit":
            s.views.append((x.t, x.home, None))
        elif x.kind == "page.fill":
            s.views.append((x.t - x.ms, x.home, x.ms))
            ttls.append(x.ttl_s)
    s.ttl_s = max(ttls, default=DEFAULT_TTL_S)
    return s


def replay(s: Schedule, changes=(), sweep_s: int = 300, first_sweep_s: float | None = None) -> tuple[list[Line], int]:
    """Run a schedule through the pipeline. Returns the log it writes and how often it read the listing store."""
    p = Pipeline(changes)
    retry = "retry" in p.changes
    ttl_s = min(SHORT_TTL_S, s.ttl_s) if "short_ttl" in p.changes else s.ttl_s
    usual_ms = round(median([v[2] for v in s.views if v[2] is not None] or [40]))
    truth: dict[str, tuple] = {}
    unclear: set[str] = set()
    touched: set[str] = set()
    queue: list = []
    reads = order = 0

    def at(t, step, *args):
        nonlocal order
        order += 1
        heapq.heappush(queue, (t, order, step, args))

    def known(t, line):
        value = (line.ver, line.status, line.price)
        held = truth.get(line.home)
        if held and held[0] == line.ver and held != value:
            unclear.add(line.home)
        if held is None or line.ver > held[0]:
            truth[line.home] = value
            unclear.discard(line.home)
        touched.add(line.home)

    def announce(t, line):
        p.emit(t, line.kind, line.home, line.ver, line.status, line.price, address=line.address)
        known(t, line)
        if line.kind == "store.checkpoint":
            for table in TABLES.values():
                p.db.execute(WRITE.format(table=table), (line.home, line.ver, line.status, line.price))

    def receive(t, d):
        x = d.line
        p.emit(t, "feed.received", x.home, x.ver, x.status, x.price, x.msg)
        known(t, x)
        if d.store_ms is not None:
            at(t + d.store_ms, store, d, d.store_failed)

    def store(t, d, failed):
        x = d.line
        touched.add(x.home)
        if p.write("store.write", t, x.home, (x.ver, x.status, x.price), x.msg, failed):
            if d.index_ms is not None:
                at(t + d.index_ms, index, d, d.index_failed)
            if d.evict_ms is not None:
                at(t + d.evict_ms, evict, d, d.evict_failed)
        elif failed and retry:
            at(t + RETRY_AFTER_MS, store, d, None)

    def index(t, d, failed):
        x = d.line
        touched.add(x.home)
        p.write("index.write", t, x.home, (x.ver, x.status, x.price), x.msg, failed)
        if failed and retry:
            at(t + RETRY_AFTER_MS, index, d, None)

    def evict(t, d, failed):
        touched.add(d.line.home)
        p.evict(t, d.line.home, d.line.ver, d.line.msg, failed)
        if failed and retry:
            at(t + RETRY_AFTER_MS, evict, d, None)

    def view(t, home, ms):
        nonlocal reads
        if copy := p.live_copy(t, home):
            p.emit(t, "page.hit", home, copy.ver)
            return
        reads += 1
        if value := p.row("listings", home):
            ms = usual_ms if ms is None else ms
            at(t + ms, fill, home, value, ms)

    def fill(t, home, value, ms):
        touched.add(home)
        p.fill(t, home, value, ms, ttl_s)

    def sweep(t, n):
        nonlocal reads
        reads += len(truth)
        for home in sorted(touched - unclear):
            value, msg = truth.get(home), f"sweep-{n}"
            if value is None:
                continue
            for kind, table in TABLES.items():
                if p.row(table, home) != value:
                    p.write(kind, t, home, value, msg)
            if (copy := p.live_copy(t, home)) and copy.ver < value[0]:
                p.evict(t, home, value[0], msg)
        touched.clear()

    if "sweep" in p.changes and s.known:
        first = min(x.t for x in s.known) + round((sweep_s if first_sweep_s is None else first_sweep_s) * 1000)
        for n, t in enumerate(range(first, s.end + 1, sweep_s * 1000), 1):
            at(t, sweep, n)
    for line in s.known:
        at(line.t, announce, line)
    for d in s.deliveries:
        at(d.line.t, receive, d)
    for t, home, ms in s.views:
        at(t, view, home, ms)
    while queue and queue[0][0] <= s.end:
        t, _, step, args = heapq.heappop(queue)
        step(t, *args)
    p.close()
    return p.lines, reads
