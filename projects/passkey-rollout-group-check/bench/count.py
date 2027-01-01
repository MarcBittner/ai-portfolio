"""Counts the filed answers against the list of right answers. It does not load the check."""

import json
from pathlib import Path

BENCH = Path(__file__).resolve().parent
RUNS = BENCH.parent / "src" / "rolloutcheck" / "static" / "runs"
WAYS = ("check", "usual")


def count(answers, right):
    out = {}
    for part in ("work", "aside"):
        tally = {way: {"broken_runs": 0, "let_through": 0, "good_runs": 0, "stopped": 0, "cannot_tell": 0,
                       "runs": 0} for way in WAYS}
        small = {way: {"runs": 0, "stop": 0, "go": 0, "not_yet": 0} for way in WAYS}
        one_day = 0
        for rid, meta in right.items():
            if meta["set"] != part:
                continue
            for run in answers[rid]:
                one_day += run["one_day"]
                for way in WAYS:
                    said = run[way]
                    if meta["right"] == "small_fall":
                        small[way]["runs"] += 1
                        small[way][said] += 1
                        continue
                    t = tally[way]
                    t["runs"] += 1
                    t["cannot_tell"] += said == "not_yet"
                    if meta["right"] == "stop":
                        t["broken_runs"] += 1
                        t["let_through"] += said == "go"
                    else:
                        t["good_runs"] += 1
                        t["stopped"] += said == "stop"
        releases = sum(m["set"] == part for m in right.values())
        runs = sum(len(answers[r]) for r, m in right.items() if m["set"] == part)
        out[part] = {"releases": releases, "runs": runs, "main": tally, "small_fall": small,
                     "usual_had_enough_after_one_day": one_day}
    out["misses"] = misses(answers, right)
    return out


def misses(answers, right):
    found = []
    for rid, meta in right.items():
        for k, run in enumerate(answers[rid]):
            wrong = (meta["right"] == "stop" and run["check"] == "go") or (
                meta["right"] == "go" and run["check"] == "stop")
            if wrong:
                found.append({"release": int(rid[1:]), "draw": k + 1, "set": meta["set"],
                              "kind": meta["kind"], "right": meta["right"], "said": run["check"],
                              "groups": run["groups"]})
    return found


def main():
    answers = json.loads((RUNS / "answers.json").read_text())
    right = json.loads((BENCH / "right.json").read_text())
    result = count(answers, right)
    (RUNS / "count.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
    for part in ("work", "aside"):
        p = result[part]
        print(part, p["releases"], "releases,", p["runs"], "runs")
        for way in WAYS:
            t, s = p["main"][way], p["small_fall"][way]
            print(f"  {way:6} broken let through {t['let_through']}/{t['broken_runs']}, good stopped "
                  f"{t['stopped']}/{t['good_runs']}, cannot tell {t['cannot_tell']}/{t['runs']}; "
                  f"small falls stopped {s['stop']}/{s['runs']}")
    print("misses of the check:", len(result["misses"]))


if __name__ == "__main__":
    main()
