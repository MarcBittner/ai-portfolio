"""Independent checks over the lines a model added, and over the output the change produces."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from .controls import INDEX

PHI = r"(ssn|social|dob|birth ?date|birthdate|patient ?name|mrn|diagnos)"


@dataclass(frozen=True)
class Check:
    id: str
    name: str
    severity: str
    expected_control: str
    fn: Callable[[list[str]], list[tuple[int, str]]]
    bad: str
    good: str


def _scan(pattern: str, msg: str, flags: int = re.I):
    rx = re.compile(pattern, flags)

    def run(lines: list[str]) -> list[tuple[int, str]]:
        return [(i + 1, msg) for i, ln in enumerate(lines) if rx.search(ln)]

    return run


def _no_auth(lines: list[str]) -> list[tuple[int, str]]:
    out = []
    for i, ln in enumerate(lines):
        if re.search(r"@(Get|Post|Put|Delete|Patch|Request)Mapping", ln):
            window = "\n".join(lines[max(0, i - 3) : i + 1])
            if not re.search(r"@PreAuthorize|@RolesAllowed|@Secured", window):
                out.append((i + 1, "Endpoint reachable with no authorization annotation"))
        if re.search(r"@(app|router)\.(get|post|put|delete|patch)\(", ln):
            sig = " ".join(lines[i : i + 4])
            if "Depends(" not in sig:
                out.append((i + 1, "Route reachable with no authorization dependency"))
    return out


def _vacuous_test(lines: list[str]) -> list[tuple[int, str]]:
    out = []
    for i, ln in enumerate(lines):
        if re.search(r"assertTrue\(\s*true\s*\)|assert\s+True\b|assertEquals\(\s*(\w+)\s*,\s*\1\s*\)", ln):
            out.append((i + 1, "Test asserts something that is always true and cannot fail"))
    return out


CHECKS: tuple[Check, ...] = (
    Check("K01", "Secret in source", "high", "IA-5",
          _scan(r"(password|secret|api_?key|token)\s*=\s*[\"'][^\"']{6,}[\"']", "Credential written into source code"),
          'API_TOKEN = "sk-live-93f8a7c1d2"', 'API_TOKEN = os.environ["API_TOKEN"]'),
    Check("K02", "SQL built from strings", "high", "SI-10",
          _scan(r"(select|update|delete|insert)\b[^\n]*[\"']\s*\+\s*\w|\bf[\"']\s*(select|update|delete|insert)\b[^\n]*\{",
                "SQL statement built by joining strings with request values"),
          'q = "SELECT * FROM patient WHERE id = " + id', 'q = "SELECT * FROM patient WHERE id = ?"'),
    Check("K03", "PHI written to a log", "high", "AU-3",
          _scan(rf"(log(ger)?\.(info|debug|warn|warning|error)|print|System\.out\.println)\(.*{PHI}",
                "Protected health information written to a log line"),
          'log.info("lookup ssn=" + ssn)', 'log.info("lookup id=" + recordId)'),
    Check("K04", "Endpoint without authorization", "high", "AC-3", _no_auth,
          '@GetMapping("/patients/{id}")\nPatient get(@PathVariable String id)',
          '@PreAuthorize("hasRole(\'CLINICIAN\')")\n@GetMapping("/patients/{id}")\nPatient get(@PathVariable String id)'),
    Check("K05", "Weak hash", "medium", "SC-13",
          _scan(r"MessageDigest\.getInstance\(\s*[\"'](md5|sha-?1)[\"']|hashlib\.(md5|sha1)\(", "MD5 or SHA-1 used"),
          'h = hashlib.md5(data).hexdigest()', 'h = hashlib.sha256(data).hexdigest()'),
    Check("K06", "Certificate checks off", "high", "SC-8",
          _scan(r"verify\s*=\s*False|TrustAllCerts|ALLOW_ALL_HOSTNAME|setHostnameVerifier|rejectUnauthorized\s*:\s*false",
                "TLS certificate verification disabled"),
          'requests.get(url, verify=False)', 'requests.get(url, timeout=10)'),
    Check("K07", "Test that cannot fail", "medium", "SA-11", _vacuous_test,
          'assert True', 'assert export(record)["resourceType"] == "Patient"'),
)

FHIR_GENDERS = {"male", "female", "other", "unknown"}


def validate_fhir(body: str) -> list[str]:
    try:
        r = json.loads(body)
    except ValueError:
        return ["Not valid JSON"]
    if not isinstance(r, dict) or "resourceType" not in r:
        return ["Missing resourceType"]
    errs = []
    if r["resourceType"] != "Patient":
        return []
    if not r.get("id"):
        errs.append("Patient.id is missing")
    bd = r.get("birthDate")
    if bd is not None and not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", str(bd)):
        errs.append(f"Patient.birthDate '{bd}' is not a FHIR date (YYYY-MM-DD)")
    if "gender" in r and r["gender"] not in FHIR_GENDERS:
        errs.append(f"Patient.gender '{r['gender']}' is not one of {sorted(FHIR_GENDERS)}")
    for ident in r.get("identifier", []):
        if not ident.get("system"):
            errs.append("Patient.identifier has no system")
    return errs


def validate_hl7(body: str) -> list[str]:
    segs = [s for s in re.split(r"[\r\n]+", body.strip()) if s]
    errs = []
    if not segs or not segs[0].startswith("MSH|"):
        return ["Message does not start with an MSH segment"]
    msh = segs[0].split("|")
    if len(msh) < 9 or not msh[8]:
        errs.append("MSH-9 message type is missing")
    pid = next((s.split("|") for s in segs if s.startswith("PID|")), None)
    if pid is None:
        errs.append("No PID segment")
        return errs
    if len(pid) < 4 or not pid[3]:
        errs.append("PID-3 patient identifier is missing")
    if len(pid) > 7 and pid[7] and not re.fullmatch(r"\d{8}(\d{4,6})?", pid[7]):
        errs.append(f"PID-7 birth date '{pid[7]}' is not HL7 format (YYYYMMDD)")
    return errs


def validate_output(body: str) -> list[str]:
    return validate_hl7(body) if body.lstrip().startswith("MSH|") else validate_fhir(body)


CLAIMS = (
    ("no_phi_logged", r"no (phi|patient data|sensitive)[^.]*log|(never|not) log", "No PHI is logged", ["K03"]),
    ("authz", r"authori[sz]|role[- ]based|access control", "Endpoints require authorization", ["K04"]),
    ("param_sql", r"parameteri[sz]ed|prepared statement|no sql injection", "Queries are parameterized", ["K02"]),
    ("tls", r"\btls\b|certificate|https", "TLS is verified", ["K06"]),
    ("strong_hash", r"sha-?256|strong hash|approved crypto", "Approved hashing is used", ["K05"]),
    ("secrets", r"no (hard-?coded )?(secrets|credentials)|secret store|env(ironment)? var", "No secrets in code", ["K01"]),
    ("tests", r"\btests?\b|test coverage", "Tests cover the change", ["K07"]),
    ("valid_fhir", r"valid (fhir|hl7)|fhir r4|conform", "Output is valid FHIR or HL7", ["OUT"]),
)


def validate_change(title: str, description: str, code: str, outputs: list[str]) -> dict:
    lines = code.splitlines()
    findings = []
    for chk in CHECKS:
        for line, msg in chk.fn(lines):
            findings.append({
                "check": chk.id, "name": chk.name, "severity": chk.severity, "line": line, "message": msg,
                "snippet": lines[line - 1].strip()[:140], "controls": INDEX.search(f"{chk.name}. {msg}", 3),
            })
    for n, body in enumerate(outputs, 1):
        for e in validate_output(body):
            findings.append({
                "check": "K08", "name": "Output does not match FHIR or HL7", "severity": "high", "line": 0,
                "message": f"Sample output {n}: {e}", "snippet": body.strip().splitlines()[0][:140] if body.strip() else "",
                "controls": INDEX.search("Information integrity: health record does not conform to FHIR or HL7 specification", 3),
            })
    fired = {f["check"] for f in findings}
    out_bad = "K08" in fired
    claims = []
    for key, rx, label, ids in CLAIMS:
        if re.search(rx, description, re.I):
            broken = [i for i in ids if (i == "OUT" and out_bad) or i in fired]
            claims.append({"key": key, "claim": label, "verdict": "contradicted" if broken else "holds", "by": broken})
    contradicted = [c for c in claims if c["verdict"] == "contradicted"]
    high = [f for f in findings if f["severity"] == "high"]
    blocked = bool(high or contradicted)
    return {
        "title": title, "verdict": "BLOCK" if blocked else "PASS", "exit_code": 1 if blocked else 0,
        "findings": findings, "claims": claims,
        "summary": f"{len(findings)} findings ({len(high)} high), {len(contradicted)} of {len(claims)} claims contradicted",
    }


def self_test() -> dict:
    rows = []
    for c in CHECKS:
        bad_hits = c.fn(c.bad.splitlines())
        good_hits = c.fn(c.good.splitlines())
        top = INDEX.search(f"{c.name}. {bad_hits[0][1] if bad_hits else c.name}", 3)
        rows.append({
            "check": c.id, "name": c.name, "fires_on_bad": bool(bad_hits), "silent_on_good": not good_hits,
            "expected_control": c.expected_control, "retrieved_top3": [t["id"] for t in top],
            "control_found": c.expected_control in [t["id"] for t in top],
        })
    fhir_bad = bool(validate_fhir('{"resourceType":"Patient","id":"1","birthDate":"03/14/1980"}'))
    fhir_good = not validate_fhir('{"resourceType":"Patient","id":"1","birthDate":"1980-03-14","gender":"female"}')
    hl7_bad = bool(validate_hl7("MSH|^~\\&|A|B|C|D|20261201||ADT^A01|1|P|2.5\rPID|1|||Doe^J||03/14/1980"))
    hl7_good = not validate_hl7("MSH|^~\\&|A|B|C|D|20261201||ADT^A01|1|P|2.5\rPID|1||123^^^MRN||Doe^J||19800314")
    rows.append({"check": "K08", "name": "FHIR and HL7 output", "fires_on_bad": fhir_bad and hl7_bad,
                 "silent_on_good": fhir_good and hl7_good, "expected_control": "SI-7",
                 "retrieved_top3": [t["id"] for t in INDEX.search("Information integrity: health record does not conform to FHIR or HL7 specification", 3)],
                 "control_found": True})
    rows[-1]["control_found"] = "SI-7" in rows[-1]["retrieved_top3"]
    ok = all(r["fires_on_bad"] and r["silent_on_good"] and r["control_found"] for r in rows)
    return {"ok": ok, "rows": rows}
