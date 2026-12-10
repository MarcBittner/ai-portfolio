"""Seeded variants of each situation, scored per class. The noise is what can make it fail:
stray single failures, unrelated releases, releases that happen to coincide, missing evidence."""
import random
from dataclasses import replace

from pageline import engine
from pageline.scenarios import BY_ID, REGIONS, TICKS, Evidence, onset

PER_CLASS = 40
EXPECT = {"bad-deploy": (True, "bad_deploy"), "provider": (True, "dependency"), "cert": (True, "certificate"),
          "blip": (False, None), "unclear": (True, "unknown")}


def variant(base_id: str, rng: random.Random):
    sc = BY_ID[base_id]
    expected = EXPECT[base_id]
    shift = rng.randint(-2, 2)
    failures = {r: tuple(t + shift for t in ticks if 0 <= t + shift < TICKS) for r, ticks in sc.failures.items()}
    for r in REGIONS:
        if not failures.get(r) and rng.random() < 0.5:
            failures[r] = (rng.randrange(TICKS),)
    delta = onset(failures) - onset(sc.failures)
    evidence = []
    for e in sc.evidence:
        f = dict(e.facts)
        for k in ("at", "first_seen", "expired_at"):
            if f.get(k) is not None:
                f[k] += delta
        evidence.append(replace(e, facts=f))
    if rng.random() < 0.5:
        evidence.append(Evidence("E8", "deploy", "unrelated release", {"service": "search-api", "at": onset(failures) - 60}))
    if base_id in ("bad-deploy", "provider", "cert") and rng.random() < 0.2:
        drop = {"bad-deploy": "log", "provider": "provider", "cert": "cert"}[base_id]
        evidence = [e for e in evidence if e.kind != drop]
        expected = (True, "unknown")
    return replace(sc, failures=failures, evidence=tuple(evidence)), expected


def evaluate() -> dict:
    rows = []
    for base_id in EXPECT:
        rng = random.Random(f"pageline-{base_id}")
        declared_ok = cause_ok = wrong_named = scored = 0
        for _ in range(PER_CLASS):
            sc, (want_declared, want_cause) = variant(base_id, rng)
            inc = engine.confirm(sc.failures)
            declared_ok += inc["declared"] == want_declared
            if want_cause:
                scored += 1
                got = engine.root_cause(sc)["cause"]
                cause_ok += got == want_cause
                wrong_named += got not in (want_cause, "unknown")
        rows.append({"class": BY_ID[base_id].title, "runs": PER_CLASS, "page_decision_right": declared_ok,
                     "cause_right": cause_ok if scored else None, "cause_runs": scored, "wrong_cause_named": wrong_named})
    return {"rows": rows}


if __name__ == "__main__":
    for row in evaluate()["rows"]:
        print(row)
