"""CI entry point: python -m rxgate <pod> exits 1 when that pod's candidate release is blocked."""

import sys

from .gate import evaluate
from .pods import PODS

pod = sys.argv[1] if len(sys.argv) > 1 else ""
if pod not in PODS:
    sys.exit(f"usage: python -m rxgate {'|'.join(PODS)}")
report = evaluate(pod, PODS[pod]["candidate"])
for c in report["checks"]:
    print("PASS" if c["ok"] else "FAIL", f"[{c['rmf']}] {c['check']}: {c['detail']}")
print(report["verdict"])
sys.exit(report["verdict"] == "BLOCKED")
