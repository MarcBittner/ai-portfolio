import json
import sys

from . import dxf, generate, hydraulics, parse, review
from .golden import PARSE_CASES, VERDICT_CASES

GATE_PARSE = 0.95


def _build(params: dict):
    return generate.build(generate.Params(**params))


def parser_eval() -> dict:
    per: dict[str, list[int]] = {}
    for text, want in PARSE_CASES:
        got = parse.rules(text)
        for k, v in want.items():
            per.setdefault(k, []).append(1 if got.get(k) == v else 0)
    fields = {k: round(sum(v) / len(v), 3) for k, v in per.items()}
    total = [x for v in per.values() for x in v]
    return {"cases": len(PARSE_CASES), "fields": fields, "accuracy": round(sum(total) / len(total), 3), "fields_checked": len(total)}


def verdict_eval() -> list[dict]:
    rows = []
    for c in VERDICT_CASES:
        net, design = _build(c["params"])
        r = hydraulics.solve(net, design)
        failed = {x["id"] for x in r["checks"] if x["status"] == "fail"}
        fx = review.fix_search(net, design)
        ok = failed == c["fail"] and (not c["fail"] or (fx["solved"] == c["fixable"]))
        rows.append({"case": c["name"], "expected_fail": sorted(c["fail"]), "got_fail": sorted(failed), "fix_steps": len(fx["steps"]), "fixed": fx["solved"], "ok": ok})
    return rows


def invariant_eval() -> dict:
    bad, n = [], 0
    for b in (2, 5):
        for h in (2, 5):
            for size in ("1.5", "2"):
                for hz in ("light", "ordinary2"):
                    params = {"hazard": hz, "branches": b, "heads_per_branch": h, "branch_size": size, "main_size": "3"}
                    net, design = _build(params)
                    r = hydraulics.solve(net, design)
                    n += 1
                    heads = sum(x["flow"] for x in r["remote_heads"])
                    if abs(heads - r["sprinkler_gpm"]) > 0.05 * len(r["remote_heads"]):
                        bad.append((params, "flow does not balance"))
                    if any(x["flow"] < r["min_head_flow"] - 0.01 for x in r["remote_heads"]):
                        bad.append((params, "a remote head is below the minimum flow"))
                    ids = {p["to"]: p for p in r["pipes"]}
                    if any(abs(p["p_in"] - p["p_out"] - p["friction"] - 0.433 * _dz(net, p)) > 0.02 for p in ids.values()):
                        bad.append((params, "pressure step is not friction plus elevation"))
    return {"layouts": n, "violations": len(bad), "detail": bad[:3]}


def _dz(net, p) -> float:
    z = {n.id: n.z for n in net.nodes}
    return z[p["to"]] - z[p["from"]]


def roundtrip_eval() -> dict:
    diffs = []
    for c in VERDICT_CASES:
        net, design = _build(c["params"])
        a = hydraulics.solve(net, design)
        back = dxf.parse(dxf.export(net))
        b = hydraulics.solve(back, design)
        diffs.append(abs(a["required_psi"] - b["required_psi"]))
    return {"layouts": len(diffs), "max_diff_psi": round(max(diffs), 4)}


def run_all() -> dict:
    parser, verdicts, inv, rt = parser_eval(), verdict_eval(), invariant_eval(), roundtrip_eval()
    failures = []
    if parser["accuracy"] < GATE_PARSE:
        failures.append(f"parser accuracy {parser['accuracy']} below {GATE_PARSE}")
    failures += [f"verdict case '{r['case']}' got {r['got_fail']}" for r in verdicts if not r["ok"]]
    if inv["violations"]:
        failures.append(f"{inv['violations']} invariant violations")
    if rt["max_diff_psi"] > 0.01:
        failures.append("DXF round trip changes the result")
    return {"parser": parser, "verdicts": verdicts, "invariants": inv, "roundtrip": rt, "gate_parse": GATE_PARSE, "gate_failures": failures}


if __name__ == "__main__":
    out = run_all()
    print(json.dumps(out, indent=1))
    sys.exit(1 if out["gate_failures"] else 0)
