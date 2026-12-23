#!/usr/bin/env python3
"""Watch the Datadog monitors for one service and environment after a deploy.

Exit 0 only if every monitor stays OK (or Warn) for the whole bake. Alert, No Data, an unreadable
API or no matching monitor all exit 1, so the pipeline rolls back.
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request


def monitors(api_url: str, service: str, env: str) -> list[dict]:
    query = urllib.parse.urlencode({"monitor_tags": f"service:{service},env:{env},release-gate"})
    request = urllib.request.Request(
        f"{api_url}/api/v1/monitor?{query}",
        headers={"DD-API-KEY": os.environ["DD_API_KEY"], "DD-APPLICATION-KEY": os.environ["DD_APP_KEY"]},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def bake(fetch, checks: int, interval: float, sleep=time.sleep) -> str | None:
    """Returns why the release must roll back, or None."""
    for check in range(checks):
        if check:
            sleep(interval)
        try:
            found = fetch()
        except (OSError, ValueError, KeyError) as e:
            return f"could not read monitors: {type(e).__name__} {e}"
        if not found:
            return "no monitor matches; an unwatched release is not a healthy one"
        bad = [f"{m['name']} is {m['overall_state']}" for m in found if m["overall_state"] not in ("OK", "Warn")]
        if bad:
            return "; ".join(bad)
    return None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True)
    parser.add_argument("--env", required=True, choices=["dev", "test", "prod"])
    parser.add_argument("--minutes", type=int, default=10)
    parser.add_argument("--interval", type=float, default=60)
    parser.add_argument("--api-url", default=os.environ.get("DD_API_URL", "https://api.datadoghq.com"))
    args = parser.parse_args(argv)
    checks = max(1, int(args.minutes * 60 / max(args.interval, 1)))
    why = bake(lambda: monitors(args.api_url, args.service, args.env), checks, args.interval)
    if why:
        print(f"##vso[task.logissue type=error]{args.service} {args.env}: {why}")
        return 1
    print(f"{args.service} {args.env}: monitors stayed healthy for {args.minutes} minutes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
