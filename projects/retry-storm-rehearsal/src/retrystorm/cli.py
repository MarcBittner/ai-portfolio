"""The same rehearsal as a check in a pipeline: exit 0 comes back, 1 stays down, 2 the input is wrong."""

import argparse
import sys
from pathlib import Path

from .advice import rehearse
from .engine import TooLarge
from .manifests import Facts, ManifestError
from .model import Trigger


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="retrystorm", description=__doc__)
    p.add_argument("manifests", help="YAML file with the services in the chain")
    p.add_argument("--rate", type=float, required=True, help="requests per second")
    p.add_argument("--service-ms", type=float, required=True, help="time one call takes in the pool")
    p.add_argument("--client-tries", type=int, default=3)
    p.add_argument("--slots-per-pod", type=int)
    p.add_argument("--slower", type=float, default=4, help="the pool gets this many times slower")
    p.add_argument("--seconds", type=float, default=45, help="for this long")
    a = p.parse_args(argv)
    facts = Facts(a.rate, a.service_ms, a.client_tries, slots_per_pod=a.slots_per_pod)
    try:
        look = rehearse(Path(a.manifests).read_text(), facts, Trigger("slow", a.slower, a.seconds))
    except (ManifestError, TooLarge, OSError, UnicodeDecodeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"one request can make {look.calls_per_request} calls to {look.reading.pool_name}")
    print(f"it can carry {look.safe_rate:.1f} requests/s while everybody retries, and gets {a.rate:g}")
    if look.outcome.recovered:
        print(f"comes back {look.outcome.recovery_s:g} s after the failure ends")
        return 0
    print("does not come back after the failure ends")
    return 1


if __name__ == "__main__":
    sys.exit(main())
