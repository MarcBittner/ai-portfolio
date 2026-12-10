"""Mesh canary verdict: plain statistics and thresholds, no model.

Decision order matters: a security gate first, then "is the baseline itself sick", then regressions that
justify a rollback, then too-few-samples, then regressions that only justify a hold.
"""

from __future__ import annotations

import math

MIN_SAMPLES = 600
MIN_ROLLBACK_N = 150
FAST_BURN = 10.0
SICK_BASELINE_BURN = 6.0
MIN_DETECT_MINUTES = 3
ROLLBACK, HOLD, PROMOTE = "rollback", "hold", "promote"
STEPS = [1, 5, 25, 50, 100]


class ScenarioError(ValueError):
    pass


def window(rows: list[dict]) -> dict:
    n = sum(r["n"] for r in rows)
    return {"n": n, "err": sum(r["err"] for r in rows), "r503": sum(r["r503"] for r in rows), "plaintext": sum(r["plaintext"] for r in rows),
            "retries": sum(r["retries"] for r in rows), "cpu_ms": sum(r["cpu_ms"] for r in rows),
            "p95": math.fsum(r["p95"] for r in rows) / len(rows)}


def zscore(x1: int, n1: int, x2: int, n2: int) -> float:
    if not n1 or not n2:
        return 0.0
    pooled = (x1 + x2) / (n1 + n2)
    var = pooled * (1 - pooled) * (1 / n1 + 1 / n2)
    return (x1 / n1 - x2 / n2) / math.sqrt(var) if var > 0 else 0.0


def _rate_check(key: str, label: str, c: dict, b: dict, fail_z: float, fail_diff: float, warn_z: float, warn_diff: float) -> dict:
    pc, pb = c[key] / c["n"], b[key] / b["n"]
    z, diff = zscore(c[key], c["n"], b[key], b["n"]), pc - pb
    status = "fail" if z >= fail_z and diff >= fail_diff else "warn" if z >= warn_z and diff >= warn_diff else "pass"
    return {"id": key, "label": label, "status": status, "canary": round(pc * 100, 2), "baseline": round(pb * 100, 2), "unit": "%",
            "detail": f"z={z:.1f}, difference {diff * 100:+.2f} points"}


def checks(c: dict, b: dict) -> list[dict]:
    out = []
    rate_c, rate_b = c["plaintext"] / c["n"], b["plaintext"] / b["n"]
    out.append({"id": "plaintext", "label": "Requests accepted without mTLS", "status": "fail" if c["plaintext"] >= 1 and rate_c > 2 * rate_b else "pass",
                "canary": c["plaintext"], "baseline": b["plaintext"], "unit": "requests",
                "detail": "hard gate: connection_security_policy=\"none\" on any new request blocks the release"})
    out.append(_rate_check("err", "Error rate", c, b, 2.58, 0.005, 1.64, 0.002))
    ratio = c["p95"] / b["p95"]
    lat_fail = ratio > 1.25 and c["p95"] - b["p95"] > 150
    out.append({"id": "p95", "label": "p95 latency", "status": "fail" if lat_fail else "warn" if ratio > 1.10 else "pass",
                "canary": round(c["p95"]), "baseline": round(b["p95"]), "unit": "ms", "detail": f"ratio {ratio:.2f}x"})
    cpu_c, cpu_b = c["cpu_ms"] / c["n"], b["cpu_ms"] / b["n"]
    cr = cpu_c / cpu_b
    out.append({"id": "cpu", "label": "CPU per request (autoscaler cost)", "status": "fail" if cr > 1.5 else "warn" if cr > 1.15 else "pass",
                "canary": round(cpu_c), "baseline": round(cpu_b), "unit": "ms",
                "detail": f"ratio {cr:.2f}x: at full traffic the autoscaler would run about {cr:.1f}x the pods"})
    out.append(_rate_check("r503", "Upstream 503s (overflow, ejection)", c, b, 2.58, 0.01, 1.64, 0.005))
    out.append(_rate_check("retries", "Requests retried by the sidecar", c, b, 2.58, 0.03, 1.64, 0.015))
    return out


def burn(errors: int, n: int, slo: float) -> float:
    return (errors / n) / (1 - slo / 100) if n else 0.0


def judge(scn: dict, minutes: int | None = None) -> dict:
    cr, br = scn["canary"], scn["baseline"]
    if minutes:
        cr, br = cr[:minutes], br[:minutes]
    c, b = window(cr), window(br)
    cks = checks(c, b)
    by = {x["id"]: x for x in cks}
    cb, bb = burn(c["err"], c["n"], scn["slo"]), burn(b["err"], b["n"], scn["slo"])
    reasons: list[str] = []
    if by["plaintext"]["status"] == "fail":
        verdict, hard = ROLLBACK, True
        reasons.append(f"{c['plaintext']} requests reached the canary without mTLS, {b['plaintext']} on the baseline. Security gate: no override.")
    elif bb >= SICK_BASELINE_BURN:
        verdict, hard = HOLD, False
        reasons.append(f"The baseline itself is burning error budget at {bb:.0f}x (canary {cb:.0f}x). The canary is not the cause: freeze promotion and do not roll back.")
    elif c["n"] >= MIN_ROLLBACK_N and (by["err"]["status"] == "fail" or by["p95"]["status"] == "fail" or cb >= FAST_BURN):
        verdict, hard = ROLLBACK, False
        if by["err"]["status"] == "fail" or cb >= FAST_BURN:
            reasons.append(f"Canary errors {by['err']['canary']}% against {by['err']['baseline']}% baseline, burning the error budget at {cb:.0f}x.")
        if by["p95"]["status"] == "fail":
            reasons.append(f"Canary p95 {by['p95']['canary']} ms against {by['p95']['baseline']} ms baseline.")
    elif c["n"] < MIN_SAMPLES:
        verdict, hard = HOLD, False
        reasons.append(f"Only {c['n']} canary requests, {MIN_SAMPLES} needed for a verdict. Extend the window; do not promote or roll back on this.")
    else:
        soft = [x for x in cks if x["status"] == "fail"]
        verdict, hard = (HOLD, False) if soft else (PROMOTE, False)
        for x in soft:
            reasons.append(f"{x['label']}: canary {x['canary']} {x['unit']} against {x['baseline']} baseline ({x['detail']}). Fix before promoting.")
        if not soft:
            reasons.append("No check failed over " + f"{c['n']} canary requests.")
    return {"verdict": verdict, "hard_gate": hard, "reasons": reasons, "checks": cks, "canary": c, "baseline": b,
            "burn": {"canary": round(cb, 1), "baseline": round(bb, 1)}, "minutes": len(cr)}


def first_detection(scn: dict) -> int | None:
    for k in range(MIN_DETECT_MINUTES, len(scn["canary"]) + 1):
        if judge(scn, k)["verdict"] == ROLLBACK:
            return k
    return None


def next_weight(weight: int) -> int:
    return next((s for s in STEPS if s > weight), 100)


def validate(raw: object) -> dict:
    if not isinstance(raw, dict):
        raise ScenarioError("expected a JSON object")
    out = {"id": "custom", "title": "Your window", "service": str(raw.get("service", "your-service"))[:60],
           "namespace": str(raw.get("namespace", "default"))[:40],
           "slo": float(raw.get("slo", 99.5)), "weight": int(raw.get("weight", 25))}
    if not 90 <= out["slo"] < 100 or not 1 <= out["weight"] <= 100:
        raise ScenarioError("slo must be between 90 and 99.99 and weight between 1 and 100")
    change = raw.get("change") or {}
    out["change"] = {"kind": str(change.get("kind", "image"))[:20], "summary": str(change.get("summary", "your change"))[:120],
                     "ref_from": str(change.get("ref_from", "previous"))[:40], "ref_to": str(change.get("ref_to", "candidate"))[:40],
                     "migration": change.get("migration") if isinstance(change.get("migration"), dict) else None}
    keys = ("n", "err", "p95", "r503", "cpu_ms", "plaintext", "retries")
    for arm in ("baseline", "canary"):
        rows = raw.get(arm)
        if not isinstance(rows, list) or not 3 <= len(rows) <= 60:
            raise ScenarioError(f"{arm}: give between 3 and 60 per-minute rows")
        clean = []
        for r in rows:
            if not isinstance(r, dict) or any(not isinstance(r.get(k), (int, float)) or r[k] < 0 for k in keys):
                raise ScenarioError(f"{arm}: each row needs non-negative numbers for {', '.join(keys)}")
            if r["n"] < 1 or any(r[k] > r["n"] for k in ("err", "r503", "plaintext", "retries")):
                raise ScenarioError(f"{arm}: n must be at least 1 and no count may exceed n")
            clean.append({k: (round(r[k]) if k != "p95" else float(r[k])) for k in keys})
        out[arm] = clean
    return out
