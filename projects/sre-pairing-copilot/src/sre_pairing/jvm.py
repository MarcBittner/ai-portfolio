"""JVM triage: parse a unified-logging G1 GC log or a jstack thread dump and compute where to look first."""

import re
import statistics

GC_RE = re.compile(r"\[(?P<up>[\d.]+)s\].*?GC\((?P<n>\d+)\) (?P<kind>Pause [A-Za-z]+(?: \([^)]*\))*) (?P<before>\d+)M->(?P<after>\d+)M\((?P<total>\d+)M\) (?P<ms>[\d.]+)ms")
THREAD_RE = re.compile(r'^"(?P<name>[^"]+)" .*?$')
STATE_RE = re.compile(r"java\.lang\.Thread\.State: (?P<state>\w+)")
WAIT_RE = re.compile(r"- waiting to lock <(?P<lock>0x[0-9a-f]+)>")
HELD_RE = re.compile(r"- locked <(?P<lock>0x[0-9a-f]+)>")
IO_FRAMES = ("SocketInputStream", "SocketDispatcher", "NioSocketImpl", "HttpURLConnection", "socketRead", "epollWait")


def parse_gc(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        m = GC_RE.search(line)
        if m:
            out.append({"up": float(m["up"]), "n": int(m["n"]), "kind": m["kind"], "before": int(m["before"]), "after": int(m["after"]), "total": int(m["total"]), "ms": float(m["ms"])})
    return out


def _slope(xs: list[float], ys: list[float]) -> float:
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / den if den else 0.0


def analyse_gc(text: str) -> dict:
    ev = parse_gc(text)
    if len(ev) < 5:
        return {"kind": "gc", "ok": False, "error": "need at least 5 GC pause lines in unified logging format (-Xlog:gc)", "findings": [], "stats": {}}
    pauses = sorted(e["ms"] for e in ev)
    span = ev[-1]["up"] - ev[0]["up"] or 1.0
    p99 = pauses[min(len(pauses) - 1, int(0.99 * len(pauses)))]
    total = ev[-1]["total"]
    full = [e for e in ev if e["kind"].startswith("Pause Full")]
    humo = [e for e in ev if "Humongous" in e["kind"]]
    overhead = sum(e["ms"] for e in ev) / 1000 / span
    post = [e for e in ev if not e["kind"].startswith("Pause Young (Concurrent")]
    slope_per_h = _slope([e["up"] for e in post], [e["after"] / total for e in post]) * 3600
    stats = {"pauses": len(ev), "span_s": round(span), "p99_ms": round(p99, 1), "max_ms": round(pauses[-1], 1), "gc_overhead_pct": round(100 * overhead, 2), "full_gcs": len(full),
             "humongous_pauses": len(humo), "heap_mb": total, "post_gc_heap_pct_last": round(100 * post[-1]["after"] / total), "post_gc_growth_pct_per_hour": round(100 * slope_per_h, 1)}
    f = []
    if slope_per_h > 0.03 and stats["post_gc_heap_pct_last"] >= 70:
        f.append({"id": "GC-LEAK", "severity": "high", "text": f"live heap after GC rises {stats['post_gc_growth_pct_per_hour']}% of the heap per hour and ends at {stats['post_gc_heap_pct_last']}%: "
                  "suspect a leak or an unbounded cache; take a heap dump before the next restart"})
    if full:
        worst = min(full, key=lambda e: e["before"] - e["after"])
        f.append({"id": "GC-FULL", "severity": "high", "text": f"{len(full)} full GC(s); the worst freed only {worst['before'] - worst['after']} MB and paused {worst['ms']:.0f} ms"})
    if len(humo) >= 3:
        f.append({"id": "GC-HUMONGOUS", "severity": "medium", "text": f"{len(humo)} collections were triggered by humongous allocations (objects over half a region): "
                  "find large arrays or buffers, or raise -XX:G1HeapRegionSize"})
    if p99 > 500 or pauses[-1] > 1000:
        f.append({"id": "GC-PAUSE", "severity": "high", "text": f"p99 pause {stats['p99_ms']} ms, max {stats['max_ms']} ms: request latency spikes will line up with these"})
    if overhead > 0.05:
        f.append({"id": "GC-OVERHEAD", "severity": "medium", "text": f"{stats['gc_overhead_pct']}% of wall time is spent in GC pauses"})
    return {"kind": "gc", "ok": True, "stats": stats, "findings": f}


def parse_threads(text: str) -> list[dict]:
    threads, cur = [], None
    for line in text.splitlines():
        m = THREAD_RE.match(line)
        if m:
            cur = {"name": m["name"], "state": "", "waiting": None, "holds": [], "top": ""}
            threads.append(cur)
            continue
        if cur is None:
            continue
        if s := STATE_RE.search(line):
            cur["state"] = s["state"]
        elif w := WAIT_RE.search(line):
            cur["waiting"] = w["lock"]
        elif h := HELD_RE.search(line):
            cur["holds"].append(h["lock"])
        elif line.strip().startswith("at ") and not cur["top"]:
            cur["top"] = line.strip()[3:]
    return threads


def analyse_threads(text: str) -> dict:
    ts = parse_threads(text)
    if not ts:
        return {"kind": "threads", "ok": False, "error": "no threads found: paste jstack output", "findings": [], "stats": {}}
    owner = {lock: t for t in ts for lock in t["holds"]}
    waiters: dict[str, list[dict]] = {}
    for t in ts:
        if t["waiting"]:
            waiters.setdefault(t["waiting"], []).append(t)
    f = []
    for t in ts:
        seen, cur = [], t
        while cur and cur["waiting"] and cur["name"] not in seen:
            seen.append(cur["name"])
            cur = owner.get(cur["waiting"])
        dup = any(x["id"] == "THREAD-DEADLOCK" and t["name"] in x["threads"] for x in f)
        if cur and cur["name"] in seen and len(seen) > 1 and seen[0] == t["name"] and not dup:
            f.append({"id": "THREAD-DEADLOCK", "severity": "high", "threads": seen, "text": "deadlock cycle: " + " -> ".join(seen + [seen[0]])})
    for lock, ws in sorted(waiters.items(), key=lambda kv: -len(kv[1])):
        o = owner.get(lock)
        if len(ws) >= 3 and o and o["waiting"] is None:
            io = any(k in o["top"] for k in IO_FRAMES)
            f.append({"id": "THREAD-LOCK-IO" if io else "THREAD-LOCK", "severity": "high", "lock": lock, "waiters": len(ws), "owner": o["name"],
                      "text": f"{len(ws)} threads are BLOCKED on {lock}, held by {o['name']} ({o['state']}) in {o['top']}"
                      + ("; the owner is waiting on network I/O while holding the lock: move the call outside the lock or add a timeout" if io else "")})
    states: dict[str, int] = {}
    for t in ts:
        states[t["state"]] = states.get(t["state"], 0) + 1
    return {"kind": "threads", "ok": True, "stats": {"threads": len(ts), "states": states}, "findings": f}


def analyse(text: str) -> dict:
    return analyse_threads(text) if '"' in text and "Thread.State" in text else analyse_gc(text)


def _gc_line(up: float, n: int, kind: str, before: int, after: int, total: int, ms: float) -> str:
    return f"[2026-12-08T14:{int(up // 60) % 60:02d}:{int(up) % 60:02d}.000+0000][{up:.3f}s][info][gc] GC({n}) {kind} {before}M->{after}M({total}M) {ms:.3f}ms"


def _gc_log(kind: str) -> str:
    out = []
    if kind == "healthy":
        for i in range(40):
            out.append(_gc_line(10 + i * 30, i, "Pause Young (Normal) (G1 Evacuation Pause)", 700 + (i * 7) % 90, 180 + (i * 3) % 20, 2048, 9 + (i * 5) % 8))
    elif kind == "leak":
        for i in range(40):
            after = 300 + i * 48
            if after > 1900:
                out.append(_gc_line(10 + i * 90, i, "Pause Full (G1 Compaction Pause)", 2040, min(2020, after), 2048, 1800 + i * 12))
            else:
                out.append(_gc_line(10 + i * 90, i, "Pause Young (Normal) (G1 Evacuation Pause)", min(2040, after + 500), after, 2048, 20 + i * 3))
    elif kind == "humongous":
        for i in range(36):
            hum = i % 3 == 0
            out.append(_gc_line(10 + i * 40, i, "Pause Young (Concurrent Start) (G1 Humongous Allocation)" if hum else "Pause Young (Normal) (G1 Evacuation Pause)",
                                1500, 400 + (i * 11) % 60, 2048, 640 + i * 5 if hum else 24 + (i * 3) % 10))
    return "\n".join(out)


def _dump(kind: str) -> str:
    def thread(name, state, top, waiting=None, holds=()):
        lines = [f'"{name}" #{abs(hash(name)) % 90 + 10} prio=5 os_prio=0 tid=0x00007f nid=0x1a runnable', f"   java.lang.Thread.State: {state}", f"\tat {top}"]
        if waiting:
            lines.append(f"\t- waiting to lock <{waiting}> (a java.util.HashMap)")
        lines += [f"\t- locked <{h}> (a java.util.HashMap)" for h in holds]
        return "\n".join(lines)
    if kind == "contention":
        ts = [thread("tenant-config-refresher", "RUNNABLE", "java.net.SocketInputStream.socketRead0(Native Method)", holds=["0x000000076ab1c0d8"])]
        ts += [thread(f"http-nio-8080-exec-{i}", "BLOCKED", "com.example.dealer.ConfigCache.get(ConfigCache.java:88)", waiting="0x000000076ab1c0d8") for i in range(1, 9)]
        ts.append(thread("GC Thread#0", "RUNNABLE", "java.lang.Thread.run(Thread.java:840)"))
    else:
        ts = [thread("order-writer", "BLOCKED", "com.example.dealer.Ledger.post(Ledger.java:51)", waiting="0x00000007aa000002", holds=["0x00000007aa000001"]),
              thread("inventory-sync-worker", "BLOCKED", "com.example.dealer.Stock.adjust(Stock.java:77)", waiting="0x00000007aa000001", holds=["0x00000007aa000002"]),
              thread("http-nio-8080-exec-1", "RUNNABLE", "java.lang.Thread.run(Thread.java:840)")]
    return "\n\n".join(ts)


SAMPLES = {
    "gc-healthy": {"title": "Healthy service", "text": _gc_log("healthy"), "expect": []},
    "gc-leak": {"title": "Heap that never comes back down", "text": _gc_log("leak"), "expect": ["GC-FULL", "GC-LEAK", "GC-PAUSE"]},
    "gc-humongous": {"title": "Latency spikes every few seconds", "text": _gc_log("humongous"), "expect": ["GC-HUMONGOUS", "GC-PAUSE"]},
    "threads-contention": {"title": "Requests pile up behind one lock", "text": _dump("contention"), "expect": ["THREAD-LOCK-IO"]},
    "threads-deadlock": {"title": "Two workers wait for each other", "text": _dump("deadlock"), "expect": ["THREAD-DEADLOCK"]},
}
