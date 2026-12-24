"""The check the composite action runs: fail the build when routing quality or cost drifts."""
import argparse
import sys

from .router import DEFAULT_THRESHOLD, evaluate


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD)
    p.add_argument("--min-pass", type=float, default=0.9)
    p.add_argument("--max-hosted", type=float, default=0.8)
    a = p.parse_args(argv)
    r = evaluate(a.threshold, "test")
    passed, hosted = r["routed_pass"] / r["tasks"], r["sent_to_hosted"] / r["tasks"]
    print(f"threshold {a.threshold}: pass {passed:.0%} (minimum {a.min_pass:.0%}), hosted {hosted:.0%} (maximum {a.max_hosted:.0%})")
    failures = [row["id"] for row in r["rows"] if not row["routed_ok"]]
    if failures:
        print("failed tasks:", ", ".join(failures))
    if passed < a.min_pass or hosted > a.max_hosted:
        print("::error::router gate failed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
