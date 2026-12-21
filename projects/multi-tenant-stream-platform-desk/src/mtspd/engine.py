from mtspd.sim import OOO, WINDOW, stream

POLICIES = {
    "restart-at-latest": "No checkpoints. The job restarts empty and reads from the newest offset.",
    "replay-from-start": "No checkpoints. The job restarts empty and replays the whole topic into an append-only sink.",
    "checkpointed": "State, watermark and read offset are snapshotted every 100 events; the sink commits only up to the snapshot.",
}


class Job:
    def __init__(self):
        self.state: dict[tuple, list] = {}
        self.maxt = float("-inf")
        self.wm = float("-inf")
        self.late = 0
        self.out: list[dict] = []

    def feed(self, e: dict) -> None:
        w = int(e["t"] // WINDOW) * WINDOW
        if w + WINDOW <= self.wm:
            self.late += 1
        else:
            c = self.state.setdefault((e["key"], w), [0, 0])
            c[0] += 1
            c[1] += e["v"]
        if e["t"] > self.maxt:
            self.maxt = e["t"]
            self.wm = self.maxt - OOO
        self._fire(False)

    def _fire(self, final: bool) -> None:
        ready = sorted((k for k in self.state if final or k[1] + WINDOW <= self.wm), key=lambda k: (k[1], k[0]))
        for k in ready:
            n, s = self.state.pop(k)
            self.out.append({"key": k[0], "win": k[1], "n": n, "sum": s})

    def finish(self) -> None:
        self._fire(True)

    def snapshot(self, next_offset: int) -> dict:
        return {"state": {k: list(v) for k, v in self.state.items()}, "maxt": self.maxt, "wm": self.wm,
                "late": self.late, "sink": len(self.out), "next": next_offset}

    @classmethod
    def restore(cls, snap: dict) -> "Job":
        j = cls()
        j.state = {k: list(v) for k, v in snap["state"].items()}
        j.maxt, j.wm, j.late = snap["maxt"], snap["wm"], snap["late"]
        return j


def baseline(evs: list[dict]) -> Job:
    j = Job()
    for e in evs:
        j.feed(e)
    j.finish()
    return j


def reconcile(base: list[dict], sink: list[dict]) -> dict:
    want = {(r["key"], r["win"]): (r["n"], r["sum"]) for r in base}
    seen: dict[tuple, int] = {}
    wrong = 0
    for r in sink:
        k = (r["key"], r["win"])
        seen[k] = seen.get(k, 0) + 1
        if seen[k] == 1 and want.get(k) != (r["n"], r["sum"]):
            wrong += 1
    return {"expected": len(want), "rows": len(sink), "correct": len(want) - wrong - sum(1 for k in want if k not in seen),
            "wrong": wrong, "missing": sum(1 for k in want if k not in seen), "duplicates": sum(v - 1 for v in seen.values())}


def run(policy: str, crash_at: int = 300, ck_every: int = 100, seed: int = 7) -> dict:
    evs = stream(seed)
    base = baseline(evs)
    job = Job()
    last = None
    taken = 0
    for e in evs[: crash_at + 1]:
        job.feed(e)
        if policy == "checkpointed" and (e["offset"] + 1) % ck_every == 0:
            last, taken = job.snapshot(e["offset"] + 1), taken + 1
    prefix = list(job.out)
    if policy == "checkpointed":
        job2 = Job.restore(last) if last else Job()
        start = last["next"] if last else 0
        prefix = prefix[: last["sink"]] if last else []
    elif policy == "restart-at-latest":
        job2, start = Job(), crash_at + 1
    else:
        job2, start = Job(), 0
    for e in evs[start:]:
        job2.feed(e)
    job2.finish()
    rec = reconcile(base.out, prefix + job2.out)
    rec.update({"policy": policy, "note": POLICIES[policy], "recovery_replay_events": crash_at + 1 - start if start <= crash_at else 0,
                "checkpoints_taken": taken, "late_dropped": job2.late, "exact": rec["wrong"] == rec["missing"] == rec["duplicates"] == 0})
    return rec


def crash_report(crash_at: int = 300) -> dict:
    evs = stream()
    base = baseline(evs)
    j, trace = Job(), []
    for e in evs:
        j.feed(e)
        if e["offset"] % 80 == 79:
            trace.append({"offset": e["offset"] + 1, "max_event_time": round(j.maxt, 1), "watermark": round(j.wm, 1), "open_windows": len(j.state)})
    return {"events": len(evs), "crash_after": crash_at + 1, "window_s": WINDOW, "out_of_orderness_s": OOO,
            "baseline": {"windows": len(base.out), "late_dropped": base.late, "total_events": sum(r["n"] for r in base.out)},
            "watermark_trace": trace, "policies": [run(p, crash_at) for p in POLICIES]}
