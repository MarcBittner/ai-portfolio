"""Runs both alarms ONCE on the 100 put-away days. Writes data/result.json with the date.

It refuses to run a second time: a figure from days that were looked at twice is not a test figure.
"""

import datetime
import json
import statistics

from set_limits import delays
from swapalarm import days, detector, replay
from swapalarm.store import DATA


def tally(good, bad, per_20, alarm) -> dict:
    def noticed(part):
        found = delays(part, per_20, alarm)
        return {"days": len(part), "noticed": len(found), "hours": round(statistics.median(found), 1) if found else None}

    return {
        "all": noticed(bad),
        "small": noticed([d for d in bad if d.drop[1] <= 0.15]),
        "large": noticed([d for d in bad if d.drop[1] >= 0.25]),
        "good_days": len(good),
        "false_alarm_days": sum(bool(alarm(d.scored(per_20))) for d in good),
    }


def main():
    path = DATA / "result.json"
    if path.exists():
        raise SystemExit("the put-away days have been run: see data/result.json")
    usual = replay.usual_shares()
    every = days.load("put_away")
    good = [d for d in every if d.drop is None]
    bad = [d for d in every if d.drop]
    out = {"date": datetime.date.today().isoformat(), "shares": {}}
    for per_20, s in replay.limits().items():
        p = int(per_20)
        out["shares"][per_20] = {
            "cusum": tally(good, bad, p, lambda x, h=s["cusum"]: detector.watch(x, usual, h).alarms),
            "simple": tally(good, bad, p, lambda x, o=s["simple"]: detector.simple(x, usual, **o)),
        }
        print(per_20, out["shares"][per_20], flush=True)
    path.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
