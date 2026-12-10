"""Offline eval: each injected fault must fail exactly its test, clean tenants must pass, parsing is labelled."""

from __future__ import annotations

from . import platform, runs, spec
from .samples import LABELLED

EXPECTED = {"shared-key": {"ISO-data"}, "broad-role": {"ISO-identity"}, "open-network": {"ISO-network"},
            "unsigned-images": {"ISO-compute"}, "wide-log-view": {"ISO-logs"}}


def run() -> dict:
    rows = []
    specs = [spec.merge(text, {})[0] for text, _ in LABELLED]
    for fault in platform.FAULTS:
        hits = sum({t["id"] for t in runs.run(s, [], fault)["tests"] if not t["ok"]} == EXPECTED[fault] for s in specs)
        rows.append({"class": f"fault: {fault}", "passed": hits, "total": len(specs)})
    clean = sum(all(t["ok"] for t in runs.run(s, [])["tests"]) for s in specs)
    rows.append({"class": "clean tenant, no false alarm", "passed": clean, "total": len(specs)})
    fields = total = 0
    for text, want in LABELLED:
        got = spec.as_dict(spec.merge(text, {})[0])
        fields += sum(got[k] == v for k, v in want.items())
        total += len(want)
    rows.append({"class": "request fields read (parser only)", "passed": fields, "total": total})
    return {"rows": rows, "ok": all(r["passed"] == r["total"] for r in rows)}


if __name__ == "__main__":
    report = run()
    for row in report["rows"]:
        print(f"{row['class']:36} {row['passed']}/{row['total']}")
    raise SystemExit(0 if report["ok"] else 1)
