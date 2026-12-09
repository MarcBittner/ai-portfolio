"""Triage is deterministic code: class, component, CVSS 3.1 base score, owner, clocks, duplicate and publish gate."""
import re

CLASSES = {
    "sandbox-escape": {"name": "Sandbox escape", "cwe": "CWE-693", "pattern": r"sandbox escape|escapes? the .{0,30}sandbox", "cia": "HHH",
                       "paved": "One bounds-checked wrapper for every host function; no raw guest pointer reaches host code.",
                       "gate": "CI fails on a new host function that is not registered through the wrapper.", "fuzz": "host_call",
                       "impact": "A deployed data transform could access resources of the host outside its sandbox.", "workaround": "Limit transform deploy rights to trusted operators."},
    "use-after-free": {"name": "Use-after-free", "cwe": "CWE-416", "pattern": r"use.after.free|freed (segment|object|memory)", "cia": "NNH",
                       "paved": "Shared ownership of segment readers for the life of a request; no raw references across a suspension point.",
                       "gate": "Run the rebalance stress test under AddressSanitizer on every change to storage or cluster code.", "fuzz": "rebalance_fetch",
                       "impact": "A client could cause a broker to stop while partitions are being moved.", "workaround": "Pause partition rebalancing until upgraded."},
    "memory-overflow": {"name": "Heap buffer overflow", "cwe": "CWE-122", "pattern": r"buffer.overflow|reads? (past|out of bounds)|out.of.bounds", "cia": "HHH",
                        "paved": "All wire decoding goes through one length-checked reader; direct pointer arithmetic on request bytes is removed.",
                        "gate": "Coverage-guided fuzzing of every request decoder with AddressSanitizer and UBSan; a new decoder needs a harness to merge.", "fuzz": "decode_batch",
                        "impact": "A network client could send a malformed request that corrupts or discloses broker memory.", "workaround": "Restrict the broker port to trusted networks."},
    "tenant-isolation": {"name": "Cross-tenant access", "cwe": "CWE-639", "pattern": r"another tenant|other tenants?'? (data|topic|message)|belonging to another", "cia": "HNN",
                         "paved": "Every data lookup takes the tenant from the session, never from the URL.",
                         "gate": "An authorization test that calls each route as a second tenant and expects a refusal.", "fuzz": None,
                         "impact": "A signed-in user could view data that belongs to another organization.", "workaround": "Disable the message viewer for shared clusters."},
    "authz": {"name": "Missing authorization check", "cwe": "CWE-862", "pattern": r"missing authori[sz]ation|not their role|without checking (the )?(role|permission)", "cia": "HHN",
              "paved": "Default-deny middleware: a route with no declared permission does not serve.",
              "gate": "CI lists every route and fails when one has no declared permission.", "fuzz": None,
              "impact": "A user with limited rights could obtain higher privileges.", "workaround": "Review API keys created recently and remove unused viewer accounts."},
    "secret-in-logs": {"name": "Secret written to logs", "cwe": "CWE-532", "pattern": r"(password|token|secret|key).{0,60}(clear text|plain ?text)|logs? the full config", "cia": "HNN",
                       "paved": "A secret type that prints as redacted; configs are logged only through it.",
                       "gate": "Secret scanning on test log output in CI.", "fuzz": None,
                       "impact": "Credentials could appear in service logs readable by operators.", "workaround": "Rotate affected credentials and restrict log access."},
}
COMPONENTS = {
    "transforms": {"name": "Data transforms SDK (Rust/Go)", "owner": "Data transforms team", "pattern": r"transform|webassembly|rust sdk"},
    "console": {"name": "Web console", "owner": "Console team", "pattern": r"console"},
    "control-plane": {"name": "Cloud control plane (Go)", "owner": "Cloud control plane team", "pattern": r"control plane"},
    "broker": {"name": "Streaming engine (C++)", "owner": "Core engine team", "pattern": r"broker|partition|produce request|wire protocol"},
}
SLA_DAYS = {"Critical": 7, "High": 30, "Medium": 90, "Low": 180}
DISCLOSURE_DAYS = 90
WEIGHTS = {"AV": {"N": .85, "A": .62, "L": .55, "P": .2}, "AC": {"L": .77, "H": .44}, "UI": {"N": .85, "R": .62},
           "C": {"H": .56, "L": .22, "N": 0}, "I": {"H": .56, "L": .22, "N": 0}, "A": {"H": .56, "L": .22, "N": 0}}
PR = {"U": {"N": .85, "L": .62, "H": .27}, "C": {"N": .85, "L": .68, "H": .5}}
ORDER = ("AV", "AC", "PR", "UI", "S", "C", "I", "A")


def roundup(x: float) -> float:
    # CVSS 3.1 specification, appendix A
    n = round(x * 100000)
    return n / 100000 if n % 10000 == 0 else (n // 10000 + 1) / 10


def cvss(m: dict) -> float:
    changed = m["S"] == "C"
    iss = 1 - (1 - WEIGHTS["C"][m["C"]]) * (1 - WEIGHTS["I"][m["I"]]) * (1 - WEIGHTS["A"][m["A"]])
    impact = 7.52 * (iss - .029) - 3.25 * (iss - .02) ** 15 if changed else 6.42 * iss
    if impact <= 0:
        return 0.0
    expl = 8.22 * WEIGHTS["AV"][m["AV"]] * WEIGHTS["AC"][m["AC"]] * PR[m["S"]][m["PR"]] * WEIGHTS["UI"][m["UI"]]
    return roundup(min((1.08 if changed else 1) * (impact + expl), 10))


def band(score: float) -> str:
    return "Critical" if score >= 9 else "High" if score >= 7 else "Medium" if score >= 4 else "Low" if score > 0 else "None"


def vector(m: dict) -> str:
    return "CVSS:3.1/" + "/".join(f"{k}:{m[k]}" for k in ORDER)


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def _quote(text: str, pattern: str) -> str:
    return next((s for s in sentences(text) if re.search(pattern, s, re.I)), "")


def metrics_from(text: str, cls: str) -> tuple[dict, list[dict]]:
    """Each exploitability metric that departs from the default carries the sentence that moved it."""
    c, i, a = CLASSES[cls]["cia"]
    m = {"AV": "N", "AC": "L", "PR": "L", "UI": "N", "S": "U", "C": c, "I": i, "A": a}
    why = []
    for key, value, pattern in (
        ("PR", "N", r"unauthenticated|no credentials|without (credentials|signing in)|pre.auth"),
        ("PR", "H", r"with admin rights|requires? admin"),
        ("AV", "L", r"\(local\)|local access"),
        ("AC", "H", r"\brace\b|by timing"),
        ("UI", "R", r"victim (clicks|opens|visits)"),
        ("S", "C", r"escape|another tenant"),
    ):
        q = _quote(text, pattern)
        if q:
            m[key] = value
            why.append({"metric": f"{key}:{value}", "quote": q})
    return m, why


def triage(report: dict, earlier: list[dict] = ()) -> dict:
    blob = f"{report['title']}. {report['text']}"
    cls = next((k for k, v in CLASSES.items() if re.search(v["pattern"], blob, re.I)), "unclassified")
    comp = next((k for k, v in COMPONENTS.items() if re.search(v["pattern"], report["title"], re.I)), None) or \
        next((k for k, v in COMPONENTS.items() if re.search(v["pattern"], blob, re.I)), "broker")
    has_repro = bool(re.search(r"steps to reproduce|proof of concept|\bpoc\b", blob, re.I))
    out = {"id": report.get("id", "NEW"), "title": report["title"], "class": cls, "component": comp, "component_name": COMPONENTS[comp]["name"],
           "owner": COMPONENTS[comp]["owner"], "duplicate_of": None, "missing": []}
    if cls == "unclassified" or not has_repro:
        out["missing"] = ([] if cls != "unclassified" else ["what goes wrong (no known vulnerability class in the text)"]) + ([] if has_repro else ["steps to reproduce"])
    if cls == "unclassified":
        return out | {"status": "needs-info", "severity": "None", "score": 0.0, "vector": None, "metrics": None, "why": [], "fix_due_day": None, "class_name": "Unclassified", "cwe": None}
    m, why = metrics_from(blob, cls)
    score = cvss(m)
    dup = next((e["id"] for e in earlier if (e["class"], e["component"]) == (cls, comp) and e["status"] == "triaged"), None)
    status = "duplicate" if dup else "needs-info" if not has_repro else "triaged"
    day = report.get("day", 1)
    return out | {"status": status, "duplicate_of": dup, "class_name": CLASSES[cls]["name"], "cwe": CLASSES[cls]["cwe"], "metrics": m, "why": why,
                  "score": score, "vector": vector(m), "severity": band(score), "fix_due_day": day + SLA_DAYS.get(band(score), 180),
                  "disclosure_day": day + DISCLOSURE_DAYS, "paved": CLASSES[cls]["paved"], "gate": CLASSES[cls]["gate"], "fuzz": harness(cls)}


def inbox(reports: list[dict]) -> list[dict]:
    done: list[dict] = []
    for r in reports:
        done.append(triage(r, done))
    return done


def harness(cls: str) -> str | None:
    target = CLASSES.get(cls, {}).get("fuzz")
    if not target:
        return None
    return (f"// starting point: fuzz/{target}_fuzz.cc (wire up the real target)\n"
            "// clang++ -g -O1 -fsanitize=fuzzer,address,undefined\n"
            "#include <cstddef>\n#include <cstdint>\n#include <span>\n\n"
            f"bool {target}(std::span<const uint8_t> input);  // the code under test\n\n"
            "extern \"C\" int LLVMFuzzerTestOneInput(const uint8_t* data, size_t size) {\n"
            f"  {target}({{data, size}});\n  return 0;\n}}\n")


def advisory(t: dict, researcher: str, fixed_version: str = "", impact: str = "") -> str:
    c = CLASSES[t["class"]]
    return (f"# Security advisory (DRAFT): {c['name']} in {t['component_name']}\n\n"
            f"Severity: {t['severity']} ({t['score']}), {t['vector']}\n"
            f"Weakness: {t['cwe']}\n"
            f"CVE: to be requested\n"
            f"Fixed in: {fixed_version or 'NOT SET'}\n\n"
            f"## Impact\n{impact or c['impact']}\n\n"
            f"## What to do\nUpgrade to the fixed version. Until then: {c['workaround']}\n\n"
            f"## Credit\nReported by {researcher} through coordinated disclosure.\n")


def check_impact(text: str) -> str | None:
    """Reason to refuse a model-written impact paragraph, or None."""
    if not text.strip():
        return "empty draft"
    if len(text) > 600:
        return "too long"
    if re.search(r"\d", text):
        return "contains a number the triage did not provide"
    if re.search(r"CVE-|CWE-", text, re.I):
        return "contains an identifier"
    if re.search(r"not (been )?exploited|no evidence|no customers?|fully (fixed|patched)|has been fixed", text, re.I):
        return "claims something nobody has verified"
    if re.search(r"steps to reproduce|crafted frame|AddressSanitizer|decode_batch|/etc/", text, re.I):
        return "leaks exploit detail"
    return None


def publish_gate(t: dict, fixed_version: str, regression_test: bool, second_reviewer: bool) -> dict:
    blockers = []
    if t["status"] != "triaged":
        blockers.append(f"report is {t['status']}, only a triaged report gets an advisory")
    if not re.fullmatch(r"\d+\.\d+\.\d+", fixed_version.strip()):
        blockers.append("no released fix version (like 24.2.7)")
    if not regression_test:
        blockers.append("no regression test or fuzz corpus entry for this bug")
    if t["severity"] in ("Critical", "High") and not second_reviewer:
        blockers.append("Critical and High advisories need a second reviewer")
    return {"ready": not blockers, "blockers": blockers}


def evaluate(reports: list[dict]) -> dict:
    results = inbox(reports)
    fields = ("class", "component", "severity", "status")
    misses = [{"id": r["id"], "field": f, "expected": r["label"][f], "got": t[f]}
              for r, t in zip(reports, results, strict=True) for f in fields
              if r["label"][f] != t[f] and not (r["label"]["class"] == "unclassified" and f == "component")]
    return {"reports": len(reports), "checks": len(reports) * len(fields) - sum(r["label"]["class"] == "unclassified" for r in reports), "misses": misses}
