"""Offline eval: each bad change must fail its check, clean tenants must pass, request reading is labelled."""

from __future__ import annotations

from . import checks, spec
from .samples import LABELLED

BAD = {
    "oversized quota": ({"cpu": 200}, "quota"),
    "floating image tag": ({"image": f"{spec.REGISTRY}/identity-edge:latest"}, "image"),
    "vulnerable image": ({"image": f"{spec.REGISTRY}/identity-edge:2.6.0"}, "scan"),
    "plaintext allowed": ({"mtls": "PERMISSIVE"}, "mtls"),
    "open to a neighbour": ({"allow_from": ["bluefin-bank"]}, "network"),
    "wildcard AWS role": ({"iam_actions": ["s3:*"]}, "iam"),
    "reads every secret": ({"secrets_path": "tenants/*"}, "secrets"),
}
CLEAN = ("harbor-health", "summit-travel", "cedar-credit")


def run() -> dict:
    rows = []
    for label, (change, expected) in BAD.items():
        hits = sum(expected in checks.evaluate({**spec.defaults(n), **change})["blocked_by"] for n in CLEAN)
        rows.append({"class": f"blocks: {label}", "passed": hits, "total": len(CLEAN)})
    clean = sum(checks.evaluate(spec.defaults(n))["mergeable"] for n in CLEAN)
    rows.append({"class": "clean tenant, no false alarm", "passed": clean, "total": len(CLEAN)})
    got = total = 0
    for text, want in LABELLED:
        tenant = spec.draft(text, {})[0]
        got += sum(tenant[k] == v for k, v in want.items())
        total += len(want)
    rows.append({"class": "request fields read (parser only)", "passed": got, "total": total})
    return {"rows": rows, "ok": all(r["passed"] == r["total"] for r in rows)}


if __name__ == "__main__":
    report = run()
    for row in report["rows"]:
        print(f"{row['class']:36} {row['passed']}/{row['total']}")
    raise SystemExit(0 if report["ok"] else 1)
