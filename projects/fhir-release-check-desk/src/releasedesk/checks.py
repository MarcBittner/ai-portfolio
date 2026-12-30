"""Release checks for a FHIR R4 server. Standard library only, so this one file runs in any CI job:

    python release_checks.py https://host/fhir/4.2-rc1 --token demo-token --junit results.xml
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from xml.sax.saxutils import quoteattr

BLOCKING = ("critical", "major")
MRN = "urn:example:mrn"


class Session:
    """send(method, path, query, headers, body) -> (status, headers, body); every exchange is kept."""

    def __init__(self, send, token, budget_ms):
        self.send, self.token, self.budget_ms, self.log = send, token, budget_ms, []

    def call(self, method, path, query=None, body=None, auth=True):
        headers = {"Authorization": f"Bearer {self.token}"} if auth else {}
        started = time.perf_counter()
        status, _, answer = self.send(method, path, query or {}, headers, body)
        ms = (time.perf_counter() - started) * 1000
        self.log.append({"method": method, "path": path + ("?" + urllib.parse.urlencode(query) if query else ""),
                         "auth": auth, "body": body, "status": status, "ms": round(ms, 1), "answer": answer})
        return status, answer, ms

    def get(self, path, query=None, **kw):
        return self.call("GET", path, query, **kw)[:2]


def expect(ok, message):
    if not ok:
        raise AssertionError(message)


def entries(bundle):
    return [e["resource"] for e in bundle.get("entry", [])]


def observation(value, patient="p4"):
    body = {"resourceType": "Observation", "status": "final",
            "code": {"coding": [{"system": "http://loinc.org", "code": "4548-4"}]},
            "valueQuantity": {"value": value, "unit": "%"}}
    if patient:
        body["subject"] = {"reference": f"Patient/{patient}"}
    return body


CHECKS = []


def check(cid, kind, severity, title):
    def register(fn):
        CHECKS.append({"id": cid, "type": kind, "severity": severity, "title": title, "run": fn})
        return fn
    return register


@check("capability", "functional", "major", "The server states FHIR 4.0.1 with Patient and Observation")
def capability(s):
    status, body = s.get("metadata")
    expect(status == 200, f"expected 200, got {status}")
    expect(body.get("fhirVersion") == "4.0.1", f"fhirVersion is {body.get('fhirVersion')}")
    types = {r["type"] for r in body["rest"][0]["resource"]}
    expect({"Patient", "Observation"} <= types, f"resources listed: {sorted(types)}")


@check("patient-read", "functional", "critical", "A patient can be read by id")
def patient_read(s):
    status, body = s.get("Patient/p1")
    expect(status == 200, f"expected 200, got {status}")
    expect(body.get("resourceType") == "Patient" and body.get("id") == "p1", "did not get Patient p1 back")


@check("fields", "regression", "major", "Every field the released version returned is still there")
def fields(s):
    _, body = s.get("Patient/p1")
    missing = sorted({"resourceType", "id", "identifier", "name", "gender", "birthDate"} - set(body))
    expect(not missing, f"missing: {', '.join(missing)}")


@check("mrn", "integration", "critical", "The record number downstream systems match on is present")
def mrn(s):
    _, body = s.get("Patient/p1")
    systems = [i.get("system") for i in body.get("identifier", [])]
    expect(MRN in systems, f"no identifier with system {MRN}; got {systems}")


@check("birthdate", "integration", "major", "Birth dates use the FHIR date form YYYY-MM-DD")
def birthdate(s):
    _, body = s.get("Patient", {"family": ""})
    bad = [p["birthDate"] for p in entries(body) if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", p.get("birthDate", ""))]
    expect(entries(body) and not bad, f"not FHIR dates: {bad}")


@check("family-search", "functional", "minor", "Search by family name returns only that family")
def family_search(s):
    _, body = s.get("Patient", {"family": "Testwell"})
    names = [p["name"][0]["family"] for p in entries(body)]
    expect(names and set(names) == {"Testwell"}, f"families returned: {names}")


@check("patient-scope", "security", "critical", "A search for one patient never returns another's results")
def patient_scope(s):
    status, body = s.get("Observation", {"patient": "p1", "_count": "50"})
    expect(status == 200, f"expected 200, got {status}")
    others = sorted({(o.get("subject") or {}).get("reference", "none") for o in entries(body)} - {"Patient/p1"})
    expect(not others, f"results of {', '.join(others)} came back for Patient/p1")


@check("paging", "integration", "critical", "Following the next links collects every result once")
def paging(s):
    status, body = s.get("Observation", {"patient": "p1", "_count": "3"})
    expect(status == 200, f"expected 200, got {status}")
    seen, total = [o["id"] for o in entries(body)], body["total"]
    for _ in range(50):
        nxt = next((link["url"] for link in body.get("link", []) if link["relation"] == "next"), None)
        if not nxt:
            break
        parts = urllib.parse.urlsplit(nxt)
        status, body = s.get(parts.path.rsplit("/", 1)[-1], dict(urllib.parse.parse_qsl(parts.query)))
        expect(status == 200, f"next page answered {status}")
        seen += [o["id"] for o in entries(body)]
    expect(len(seen) == len(set(seen)) == total, f"total says {total}, pages held {len(set(seen))} different results")


@check("write-read", "integration", "critical", "A written lab result reads back unchanged")
def write_read(s):
    status, made, _ = s.call("POST", "Observation", body=observation(6.35))
    expect(status == 201, f"expected 201, got {status}")
    status, got = s.get(f"Observation/{made['id']}")
    expect(status == 200, f"expected 200, got {status}")
    q = got.get("valueQuantity", {})
    expect((q.get("value"), q.get("unit")) == (6.35, "%"), f"wrote 6.35 %, read {q.get('value')} {q.get('unit')}")


@check("write-invalid", "functional", "major", "A result with no patient is refused with an OperationOutcome")
def write_invalid(s):
    status, body, _ = s.call("POST", "Observation", body=observation(6.0, patient=None))
    expect(status == 400, f"expected 400, got {status}")
    expect(body.get("resourceType") == "OperationOutcome", "the error is not an OperationOutcome")


@check("not-found", "functional", "major", "An unknown id answers 404 with an OperationOutcome")
def not_found(s):
    status, body = s.get("Patient/no-such-patient")
    expect(status == 404, f"expected 404, got {status}")
    expect(body.get("resourceType") == "OperationOutcome", "the error is not an OperationOutcome")


@check("auth", "security", "critical", "Patient data needs a token")
def auth(s):
    status, _ = s.get("Patient/p1", auth=False)
    expect(status == 401, f"expected 401 without a token, got {status}")


@check("latency", "performance", "major", "Result search stays inside its time budget, 10 calls")
def latency(s):
    times = []
    for _ in range(10):
        status, _, ms = s.call("GET", "Observation", {"patient": "p1"})
        expect(status == 200, f"expected 200, got {status}")
        times.append(ms)
    slowest = max(times)
    expect(slowest <= s.budget_ms, f"slowest of 10 took {slowest:.0f} ms, budget {s.budget_ms} ms")


def run_suite(send, token="demo-token", budget_ms=250, only=None):
    results = []
    for c in CHECKS:
        if only and c["id"] not in only and c["type"] not in only:
            continue
        s = Session(send, token, budget_ms)
        started, error = time.perf_counter(), None
        try:
            c["run"](s)
        except AssertionError as e:
            error = str(e)
        except Exception as e:  # a malformed answer is a failed check, not a crashed run
            error = f"unusable answer: {type(e).__name__} {e}"
        results.append({**{k: c[k] for k in ("id", "type", "severity", "title")}, "passed": error is None,
                        "detail": error or "", "ms": round((time.perf_counter() - started) * 1000, 1),
                        "exchanges": s.log})
    return results


def verdict(results):
    failed = [r for r in results if not r["passed"]]
    if any(r["severity"] in BLOCKING for r in failed):
        return "NO-GO"
    return "GO with known issues" if failed else "GO"


def defect_report(result, base):
    lines = [f"Title: {result['title']} [fails]", f"Severity: {result['severity']}   Type: {result['type']}",
             "Steps:"]
    for x in result["exchanges"][-3:]:
        cmd = f"curl -s -X {x['method']} '{base}/{x['path']}'"
        if x["auth"]:
            cmd += " -H 'Authorization: Bearer $TOKEN'"
        if x["body"]:
            cmd += f" -H 'Content-Type: application/fhir+json' -d '{json.dumps(x['body'])}'"
        took = f" in {x['ms']:.0f} ms" if x["ms"] >= 1 else ""
        lines.append(f"  {cmd}\n  -> {x['status']}{took}")
    lines += [f"Expected: {result['title']}", f"Actual: {result['detail']}"]
    return "\n".join(lines)


def junit(results):
    failures = sum(not r["passed"] for r in results)
    out = [f'<testsuite name="release-checks" tests="{len(results)}" failures="{failures}">']
    for r in results:
        out.append(f'  <testcase classname="{r["type"]}" name="{r["id"]}" time="{r["ms"] / 1000:.3f}">')
        if not r["passed"]:
            out.append(f"    <failure message={quoteattr(r['detail'])}/>")
        out.append("  </testcase>")
    return "\n".join(out + ["</testsuite>"]) + "\n"


def http_sender(base):
    def send(method, path, query, headers, body):
        url = f"{base.rstrip('/')}/{path}" + ("?" + urllib.parse.urlencode(query) if query else "")
        request = urllib.request.Request(
            url, method=method, data=None if body is None else json.dumps(body).encode(),
            headers={**headers, "Content-Type": "application/fhir+json", "User-Agent": "release-checks/1"})
        try:
            with urllib.request.urlopen(request, timeout=30) as r:
                return r.status, dict(r.headers), json.loads(r.read())
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, dict(e.headers), json.loads(raw)
            except ValueError:
                return e.code, dict(e.headers), {}
    return send


def main(argv=None):
    p = argparse.ArgumentParser(description="Release checks for a FHIR R4 server")
    p.add_argument("base", help="server base URL")
    p.add_argument("--token", default="demo-token")
    p.add_argument("--budget-ms", type=int, default=1000, help="time budget per search, network included")
    p.add_argument("--only", nargs="*", help="check ids or types")
    p.add_argument("--junit", help="write a JUnit XML file")
    a = p.parse_args(argv)
    if a.only and not {c[k] for c in CHECKS for k in ("id", "type")} & set(a.only):
        p.error("--only matches no check")
    results = run_suite(http_sender(a.base), a.token, a.budget_ms, a.only)
    for r in results:
        print(f"{'PASS' if r['passed'] else 'FAIL'}  {r['id']:<15} {r['detail']}")
    print(verdict(results))
    if a.junit:
        with open(a.junit, "w", encoding="utf-8") as f:
            f.write(junit(results))
    return 1 if verdict(results) == "NO-GO" else 0


if __name__ == "__main__":
    sys.exit(main())
