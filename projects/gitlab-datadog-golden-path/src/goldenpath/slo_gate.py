"""Fail the pipeline when the Datadog SLO has spent too much of its error budget."""

import json
import os
import sys
import urllib.request

MIN_BUDGET = 25.0


def budget_remaining(sli_percent: float, target_percent: float) -> float:
    allowed = 100.0 - target_percent
    return round((allowed - (100.0 - sli_percent)) / allowed * 100.0, 1)


def fetch_sli(slo_id: str, env: dict, opener=urllib.request.urlopen, now: int = 0) -> float:
    url = (f"https://api.{env.get('DD_SITE', 'ddog-gov.com')}/api/v1/slo/{slo_id}/history"
           f"?from_ts={now - 30 * 86400}&to_ts={now}")
    request = urllib.request.Request(url, headers={"DD-API-KEY": env["DD_API_KEY"],
                                                   "DD-APPLICATION-KEY": env["DD_APP_KEY"]})
    with opener(request, timeout=20) as response:
        return float(json.load(response)["data"]["overall"]["sli_value"])


def main(env=os.environ, opener=urllib.request.urlopen, now: int = 0) -> int:
    import time

    if not env.get("SLO_ID"):
        print("No production SLO yet (first release): PASS")
        return 0
    sli = fetch_sli(env["SLO_ID"], env, opener, now or int(time.time()))
    left = budget_remaining(sli, float(env["SLO_TARGET"]))
    ok = left >= MIN_BUDGET
    print(f"SLI {sli:.3f}%, error budget left {left}%, minimum {MIN_BUDGET}%: {'PASS' if ok else 'BLOCK'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
