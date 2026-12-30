"""Registry, release gate, monitoring and rollback for one visitor session."""
from functools import lru_cache

from amgate import data, model

MIN_ROWS = 60
SLICE_DROP = 0.05
P95_BUDGET_MS = 25.0
SIZE_BUDGET_KB = 64.0


@lru_cache(maxsize=1)
def launch_weights() -> tuple:
    w, _ = model.train({}, data.launch_rows(), epochs=4)
    return tuple(w.items())


def contract(rows: list[dict]) -> list[dict]:
    held = {r["q"] for r in data.HOLDOUT + data.LATER_HOLDOUT}
    leaked = sum(r["q"] in held for r in rows)
    return [
        {"name": "enough examples", "ok": len(rows) >= MIN_ROWS, "detail": f"{len(rows)} rows, at least {MIN_ROWS} needed"},
        {"name": "no test questions in training", "ok": not leaked, "detail": f"{leaked} rows are test questions"},
    ]


def gate(new: dict, old: dict) -> list[dict]:
    drops = [s for s in data.SOURCES if new["slices"][s] < old["slices"][s] - SLICE_DROP]
    return [
        {"name": "ranking (NDCG@5)", "ok": new["ndcg5"] >= old["ndcg5"], "detail": f"{old['ndcg5']} -> {new['ndcg5']}"},
        {"name": "right answer first", "ok": new["accuracy"] >= old["accuracy"], "detail": f"{old['accuracy']:.0%} -> {new['accuracy']:.0%}"},
        {"name": "no source gets worse", "ok": not drops,
         "detail": "worse: " + ", ".join(f"{s} {old['slices'][s]:.0%} -> {new['slices'][s]:.0%}" for s in drops) if drops else f"no source down more than {SLICE_DROP:.0%}"},
        {"name": "latency (p95)", "ok": new["p95_ms"] <= P95_BUDGET_MS, "detail": f"{new['p95_ms']} ms, budget {P95_BUDGET_MS:.0f} ms"},
        {"name": "size", "ok": new["size_kb"] <= SIZE_BUDGET_KB, "detail": f"{new['size_kb']} KB, budget {SIZE_BUDGET_KB:.0f} KB"},
    ]


class Session:
    def __init__(self) -> None:
        w = dict(launch_weights())
        self.versions = [{"version": 1, "status": "serving", "batch": "launch set", "weights": w, "bits": 64}]
        self.previous: list[int] = []
        self.weeks: list[dict] = []
        self.log: list[str] = ["v1 serving, trained on the launch set"]

    @property
    def serving(self) -> dict:
        return next(v for v in self.versions if v["status"] == "serving")

    def _serve(self, version: int) -> None:
        self.serving["status"] = "retired"
        next(v for v in self.versions if v["version"] == version)["status"] = "serving"

    def release(self, batch: str, small: bool) -> dict:
        rows = data.batch(batch)
        checks = contract(rows)
        out = {"batch": batch, "rows": len(rows), "contract": checks, "trained": False, "promoted": False, "gate": []}
        if not all(c["ok"] for c in checks):
            self.log.append(f"{batch}: rejected before training")
            return out | {"verdict": "Rejected before training. v%d keeps serving." % self.serving["version"]}
        champ = self.serving
        weights, losses = model.train(champ["weights"], rows)
        bits = 8 if small else 64
        if small:
            full_kb = model.size_kb(weights, 64)
            weights = model.compress(weights)
            out["compressed"] = {"from_kb": full_kb, "to_kb": model.size_kb(weights, 8)}
        later = batch == "later_wording" or any(w["wording"] == "later" for w in self.weeks)
        test = data.HOLDOUT + data.LATER_HOLDOUT if later else data.HOLDOUT
        out["test_questions"] = len(test)
        old = model.evaluate(champ["weights"], test, champ["bits"])
        new = model.evaluate(weights, test, bits)
        checks = gate(new, old)
        ok = all(c["ok"] for c in checks)
        version = len(self.versions) + 1
        self.versions.append({"version": version, "status": "held", "batch": batch, "weights": weights, "bits": bits})
        if ok:
            self.previous.append(champ["version"])
            self._serve(version)
        del self.versions[1:-6]
        self.log.append(f"v{version} from {batch}: {'promoted' if ok else 'held'}")
        verdict = f"v{version} passed every check and is now serving." if ok else f"v{version} is held. v{champ['version']} keeps serving."
        return out | {"trained": True, "version": version, "losses": losses, "old": old, "new": new, "gate": checks, "promoted": ok, "verdict": verdict}

    def week(self, wording: str) -> dict:
        rows = data.LATER_HOLDOUT if wording == "later" else data.HOLDOUT
        champ = self.serving
        base = model.evaluate(champ["weights"], data.HOLDOUT, champ["bits"])
        live = model.evaluate(champ["weights"], rows, champ["bits"])
        unseen = [w for r in rows for w in r["words"] if not any(f.startswith(f"pair:{w}|") or f.startswith(f"cue:{w}|") for f in champ["weights"])]
        rate = round(len(unseen) / sum(len(r["words"]) for r in rows), 3)
        alarm = live["accuracy"] < base["accuracy"] - 0.10
        week = {"week": len(self.weeks) + 1, "wording": wording, "version": champ["version"], "accuracy": live["accuracy"],
                "expected": base["accuracy"], "unseen": rate, "p95_ms": live["p95_ms"], "alarm": alarm, "misses": live["misses"]}
        self.weeks = (self.weeks + [week])[-8:]
        return week

    def rollback(self) -> dict:
        kept = {v["version"] for v in self.versions}
        while self.previous:
            back = self.previous.pop()
            if back in kept:
                was = self.serving["version"]
                self._serve(back)
                self.log.append(f"rolled back from v{was} to v{back}")
                return {"ok": True, "message": f"v{back} is serving again."}
        return {"ok": False, "message": "There is no earlier serving version to go back to."}

    def ask(self, text: str) -> dict:
        qw = data.words(text)
        champ = self.serving
        newest = self.versions[-1]
        show = lambda v: {"version": v["version"], "top": [{"score": round(s, 2), "source": data.DOCS[i]["source"], "text": data.DOCS[i]["text"]}
                                                          for s, i in model.rank(v["weights"], qw)[:3]]}
        return {"serving": show(champ), "newest": show(newest) if newest is not champ else None}

    def state(self) -> dict:
        return {"serving": self.serving["version"], "log": self.log[-8:], "weeks": self.weeks,
                "versions": [{k: v[k] for k in ("version", "status", "batch")} for v in self.versions]}
