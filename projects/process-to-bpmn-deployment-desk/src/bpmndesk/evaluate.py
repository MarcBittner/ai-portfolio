"""Offline eval: BPMN structure checks and incident classification, per class."""
from collections import Counter

from bpmndesk import bpmn, diagnose, engine, legacy
from bpmndesk.cases import CASES, SAMPLES
from bpmndesk.parse import parse

GEN_CASES = [
    ("claim", True, {"tasks": 4, "gateways": 1}),
    ("triage", True, {"tasks": 4, "gateways": 1}),
    ("vague", False, {}),
    ("A loan is submitted. Check the credit in the bureau system. Notify the applicant.", True, {"tasks": 2, "gateways": 0}),
    ("", False, {}),
]
PARAPHRASES = [
    ("schema_mismatch", "ERROR java.time.format.DateTimeParseException: Text '31012025' could not be parsed; value does not match format yyyyMMdd"),
    ("schema_mismatch", "worker failed: ValueError time data '31012025' does not match format '%Y%m%d'"),
    ("soft_error_200", "HTTP 200 OK, body: ERR07 POLICY LOCKED BY NIGHTLY BATCH; mapper threw"),
    ("soft_error_200", "response status 200, payload begins ERR04 NO SUCH POLICY, downstream NPE"),
    ("timeout_no_retry", "java.net.SocketTimeoutException: Read timed out after 2000 ms"),
    ("timeout_no_retry", "request timeout after 2000 ms, retries=0, job failed"),
    ("auth_expired", "legacy gateway answered 401 Unauthorized: token expired at 02:00Z"),
    ("auth_expired", "HTTP 401 UNAUTHORIZED from policy endpoint"),
    ("unknown", "worker heartbeat ok, queue depth 3"),
]


def generation() -> dict:
    rows = []
    for key, ok, want in GEN_CASES:
        text = SAMPLES.get(key, key)
        m = parse(text)
        errs = list(m.errors)
        got = {}
        if not errs:
            g = bpmn.build_graph(m)
            errs = bpmn.validate(g)
            f = bpmn.facts(g)
            got = {"tasks": f["tasks"], "gateways": len(f["gateways"])}
        passed = (not errs) == ok and all(got.get(k) == v for k, v in want.items())
        rows.append({"case": key if key in SAMPLES else text[:40] or "(empty)", "expect_valid": ok, "valid": not errs, "pass": passed})
    return {"rows": rows, "passed": sum(r["pass"] for r in rows), "total": len(rows)}


def incidents() -> dict:
    items = list(PARAPHRASES)
    m = parse(SAMPLES["claim"])
    g = bpmn.build_graph(m)
    kinds = {"date_format": "schema_mismatch", "soft_error": "soft_error_200", "slow": "timeout_no_retry", "auth_expired": "auth_expired"}
    for fault, want in kinds.items():
        r = engine.run(g, CASES["small"], engine.default_config(), fault)
        items.append((want, "\n".join(r["log"])))
    r = engine.run(g, CASES["small"], engine.default_config(), "none")
    items.append(("unknown", "\n".join(r["log"])))
    stats: dict[str, Counter] = {}
    for want, text in items:
        got = diagnose.classify(text)
        c = stats.setdefault(want, Counter())
        c["n"] += 1
        c["tp"] += got == want
        stats.setdefault(got, Counter())["pred"] += 1
        if got == want:
            stats[got]["pred_ok"] += 1
    table = []
    for k in sorted(stats):
        c = stats[k]
        table.append({"class": k, "n": c["n"], "recall": round(c["tp"] / c["n"], 2) if c["n"] else None,
                      "precision": round(c["pred_ok"] / c["pred"], 2) if c["pred"] else None})
    fixes = []
    for fault in kinds:
        cfg = engine.default_config()
        r1 = engine.run(g, CASES["small"], cfg, fault)
        pr = diagnose.propose(diagnose.classify("\n".join(r1["log"])), cfg)
        cfg.update(pr["patch"] if pr else {})
        r2 = engine.run(g, CASES["small"], cfg, fault)
        fixes.append({"fault": fault, "incident": r1["status"] == "incident", "after_patch": r2["status"]})
    return {"table": table, "total": len(items), "correct": sum(diagnose.classify(t) == w for w, t in items),
            "patch_reruns": fixes, "faults": list(legacy.FAULTS)}
