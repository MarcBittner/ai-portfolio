"""The release gates. The page and both pipeline files run these same functions."""
import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from packaging.version import Version

from gatedesk.faults import FAULTS

PROJECT = Path(__file__).resolve().parents[2]
VENDOR = PROJECT / "vendor"
COVERAGE_FLOOR = 80.0
LINT_HIGH = {"E902", "E999", "F821", "F822", "F823", "S301", "S307", "S324", "S501", "S502", "S506", "S602", "S605"}
LINT_MEDIUM = {"B006", "B008", "S102", "S103", "S104", "S108", "S113", "S202", "S306", "S310", "S314", "S608", "S701"}
DEPENDENCY_STOPS = {"MODERATE", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN"}
SECRETS = [
    ("cloud access key id", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("password inside a database address", re.compile(r"(postgres(ql)?|mysql)://[^/\s:]+:[^@\s{$]+@")),
    ("secret written into code", re.compile(r"(?i)(password|secret|api_key|token)\w*\s*=\s*[\"'][^\"'{$]{6,}[\"']")),
]


def environment(extra=None) -> dict:
    env = {"PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"), "PYTHONDONTWRITEBYTECODE": "1",
           "HOME": tempfile.gettempdir(), "LANG": "C.UTF-8"}
    if VENDOR.is_dir():
        env["PYTHONPATH"] = str(VENDOR)
    env.update(extra or {})
    return env


def ruff_command() -> list[str]:
    vendored = VENDOR / "bin" / "ruff"
    if vendored.exists():
        return [str(vendored)]
    found = shutil.which("ruff")
    return [found] if found else [sys.executable, "-m", "ruff"]


def run(command, cwd, env=None) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=cwd, env=env or environment(), capture_output=True, text=True, timeout=60)


def finding(file, line, message):
    return {"file": file, "line": line, "message": message}


def result(gate, name, findings, measured, policy, raw, source="ran just now"):
    return {"gate": gate, "name": name, "passed": not findings, "findings": findings, "measured": measured,
            "policy": policy, "raw": raw, "source": source}


def lint(sample: Path) -> dict:
    command = ["check", "--isolated", "--no-cache", "--select", "E,F,B,S", "--line-length", "120",
               "--output-format", "json", "."]
    done = run(ruff_command() + command, sample)
    if done.returncode not in (0, 1):
        raise RuntimeError(f"ruff did not run: {done.stderr[-400:]}")
    seen, stops = {"high": 0, "medium": 0, "low": 0}, []
    items = json.loads(done.stdout)
    for item in items:
        code = item["code"] or "E999"
        severity = "high" if code in LINT_HIGH else "medium" if code in LINT_MEDIUM else "low"
        seen[severity] += 1
        if severity != "low":
            name = os.path.relpath(item["filename"], sample.resolve())
            stops.append(finding(name, item["location"]["row"], f"{severity}: {code} {item['message']}"))
    raw = "$ ruff " + " ".join(command) + "\n" + json.dumps(
        [{**i, "filename": os.path.relpath(i["filename"], sample.resolve())} for i in items], indent=1)
    return result("lint", "Static analysis (Ruff)", stops,
                  f"{seen['high']} high, {seen['medium']} medium, {seen['low']} low",
                  "No high or medium finding. gates.py sets the severity of each rule; unlisted rules are low.", raw)


def sandbox_and_coverage(sample: Path, scratch: Path) -> tuple[dict, dict]:
    data, report, guard_report = scratch / "coverage.data", scratch / "coverage.json", scratch / "guard.json"
    env = environment({"GUARD_REPORT": str(guard_report), "COVERAGE_FILE": str(data)})
    base = [sys.executable, "-m", "coverage"]
    tests = run(base + ["run", "--source=.", "--omit=tests/*", str(Path(__file__).with_name("guard.py"))], sample, env)
    if not guard_report.exists():
        raise RuntimeError(f"the tests did not run: {tests.stderr[-400:]}")
    guard = json.loads(guard_report.read_text())
    stops = [finding(c["file"], c["line"], f"outbound call to {c['host']} refused: the sandbox uses canned data only")
             for c in guard["calls"]]
    unique = list({(s["file"], s["line"]): s for s in stops}.values())
    if guard["failed"] and not unique:
        unique = [finding("tests", 0, f"{guard['failed']} of {guard['ran']} tests failed")]
    sandbox = result("sandbox", "Sandbox tests, network refused", unique,
                     f"{guard['ran']} tests, {guard['failed']} failed, {len(guard['calls'])} outbound calls",
                     "All tests pass and no connection leaves the sandbox.", tests.stdout + tests.stderr)
    done = run(base + ["json", "-o", str(report)], sample, env)
    if done.returncode:
        raise RuntimeError(f"coverage report failed: {done.stdout[-400:]}{done.stderr[-400:]}")
    text = run(base + ["report", "-m"], sample, env).stdout
    numbers = json.loads(report.read_text())
    percent = numbers["totals"]["percent_covered"]
    stops = []
    if percent < COVERAGE_FLOOR:
        for name, info in sorted(numbers["files"].items(), key=lambda kv: -len(kv[1]["missing_lines"])):
            if info["missing_lines"]:
                stops.append(finding(name, info["missing_lines"][0],
                                     f"{len(info['missing_lines'])} statements never run, the first on this line"))
    coverage = result("coverage", "Statement coverage", stops,
                      f"{percent:.1f} % of {numbers['totals']['num_statements']} statements",
                      f"At least {COVERAGE_FLOOR:.0f} % of statements run by the tests.",
                      "$ coverage report -m\n" + text)
    return sandbox, coverage


def secrets(sample: Path) -> dict:
    stops, files = [], 0
    for path in sorted(p for p in sample.rglob("*") if p.is_file()):
        files += 1
        for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
            for label, pattern in SECRETS:
                if pattern.search(line):
                    stops.append(finding(str(path.relative_to(sample)), number, label))
    raw = f"searched {files} files for: " + ", ".join(label for label, _ in SECRETS) + f"\nfound: {len(stops)}"
    return result("secrets", "No credentials in the sandbox", stops, f"{len(stops)} found in {files} files",
                  "The public sandbox carries no credential.", raw)


def dependencies(sample: Path, project: Path = PROJECT) -> dict:
    snapshot = json.loads((project / "reports" / "advisories.json").read_text())
    stops, lines = [], []
    for number, line in enumerate((sample / "requirements.txt").read_text().splitlines(), 1):
        if "==" not in line:
            stops.append(finding("requirements.txt", number, "not pinned to one version"))
            continue
        name, version = (part.strip() for part in line.split("=="))
        if name.lower() not in snapshot["packages"]:
            stops.append(finding("requirements.txt", number, f"{name} is not in the advisory snapshot"))
            continue
        hits = [a for a in snapshot["advisories"]
                if a["package"] == name.lower() and version in a["versions"] and a["severity"] in DEPENDENCY_STOPS]
        lines.append(f"{name}=={version}: {len(hits)} advisories")
        for hit in hits:
            later = [v for v in hit["fixed"] if Version(v) > Version(version)]
            stops.append(finding("requirements.txt", number,
                                 f"{name} {version}: {hit['id']} {hit['severity']} {hit['summary']}".strip()
                                 + (f" (fixed in {min(later, key=Version)})" if later else "")))
    raw = f"advisories from {snapshot['source']}, taken {snapshot['taken']}\n" + "\n".join(lines) + "".join(
        f"\n{s['message']}" for s in stops)
    return result("dependencies", "Dependency scan", stops, f"{len(stops)} advisories against {len(lines)} packages",
                  "No known advisory against a pinned version.", raw,
                  f"matched now against an OSV snapshot of {snapshot['taken']}")


def container(sample: Path, project: Path = PROJECT) -> dict:
    lines = (sample / "Dockerfile").read_text().splitlines()
    number, image = next((n, line.split()[1]) for n, line in enumerate(lines, 1) if line.startswith("FROM "))
    reports = [json.loads(p.read_text()) for p in sorted((project / "reports").glob("container-*.json"))]
    report = next((r for r in reports if r["image"] == image), None)
    if report is None:
        stops = [finding("Dockerfile", number, f"no scan report for {image}: an unscanned image cannot be released")]
        return result("container", "Container image scan", stops, "not scanned", "A scanned base image.", "",
                      "no report")
    bad = [f for f in report["findings"] if f["severity"] in ("HIGH", "CRITICAL") and f["fixed"]]
    critical = sum(f["severity"] == "CRITICAL" for f in bad)
    stops = [finding("Dockerfile", number,
                     f"{len(bad)} high or critical vulnerabilities with a fix ({critical} critical), for example "
                     f"{bad[0]['id']} in {bad[0]['package']} {bad[0]['installed']}")] if bad else []
    raw = f"$ {report['command']} {image}\n" + json.dumps(report["findings"][:60], indent=1)
    if len(report["findings"]) > 60:
        raw += f"\n... {len(report['findings']) - 60} more in reports/"
    return result("container", "Container image scan", stops,
                  f"{len(bad)} high or critical with a fix, image {image.split('@')[0]}",
                  "No high or critical vulnerability that has a fixed version.", raw,
                  f"{report['tool']} report of {report['scanned']}")


def terraform(project: Path = PROJECT) -> dict:
    manifest = json.loads((project / "reports" / "terraform.json").read_text())
    stops = [finding(f"infra/{name}", 1, "changed since it was validated and scanned")
             for name, digest in manifest["files"].items()
             if hashlib.sha256((project / "infra" / name).read_bytes()).hexdigest() != digest]
    stops += [finding("infra", 1, "the scan found a problem")] if manifest["trivy"]["failures"] else []
    raw = (project / "reports" / "terraform-validate.txt").read_text() + "\n$ trivy config infra\n" + (
        project / "reports" / "terraform-scan.txt").read_text()
    return result("terraform", "Terraform validate and scan", stops,
                  f"{manifest['trivy']['checks_passed']} checks passed, {manifest['trivy']['failures']} failed",
                  "Valid, formatted, no failed check, and the files are the ones that were checked.", raw,
                  f"report of {manifest['taken']}")


def tree_digest(sample: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(p for p in sample.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        if path.name.startswith(".coverage"):
            continue
        digest.update(f"{path.relative_to(sample)}\0".encode() + path.read_bytes() + b"\0")
    return digest.hexdigest()


def diff(before: Path, after: Path) -> str:
    names = sorted({str(p.relative_to(root)) for root in (before, after) for p in root.rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts})
    out = []
    for name in names:
        old = (before / name).read_text().splitlines() if (before / name).exists() else []
        new = (after / name).read_text().splitlines() if (after / name).exists() else []
        out.extend(difflib.unified_diff(old, new, f"a/{name}", f"b/{name}", lineterm="", n=2))
    return "\n".join(out)


def release_run(faults: list[str], repaired: list[str]) -> dict:
    """One run on a private copy of the sample service."""
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="gate-run-") as scratch_name:
        scratch = Path(scratch_name)
        sample = scratch / "sample"
        shutil.copytree(PROJECT / "sample", sample, ignore=shutil.ignore_patterns("__pycache__"))
        for name, fault in FAULTS.items():
            if name in faults:
                fault["apply"](sample)
                if name in repaired:
                    fault["repair"](sample)
        digest, changes = tree_digest(sample), diff(PROJECT / "sample", sample)
        sandbox, coverage = sandbox_and_coverage(sample, scratch)
        gates = [lint(sample), sandbox, coverage, secrets(sample), dependencies(sample), container(sample),
                 terraform()]
    return {"gates": gates, "passed": all(g["passed"] for g in gates), "tree_sha256": digest, "diff": changes,
            "seconds": round(time.monotonic() - started, 1)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Run one release gate on a service folder.")
    parser.add_argument("gate", choices=["lint", "sandbox", "coverage", "secrets", "dependencies", "container",
                                         "terraform", "all"])
    parser.add_argument("--service", type=Path, default=PROJECT / "sample")
    args = parser.parse_args(argv)
    sample = args.service.resolve()
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(scratch) / "sample"
        shutil.copytree(sample, work, ignore=shutil.ignore_patterns("__pycache__"))
        makers = {"lint": lambda: [lint(work)], "secrets": lambda: [secrets(work)],
                  "dependencies": lambda: [dependencies(work)], "container": lambda: [container(work)],
                  "terraform": lambda: [terraform()],
                  "sandbox": lambda: [sandbox_and_coverage(work, Path(scratch))[0]],
                  "coverage": lambda: [sandbox_and_coverage(work, Path(scratch))[1]]}
        wanted = list(makers) if args.gate == "all" else [args.gate]
        results = [gate for name in wanted for gate in makers[name]()]
    for gate in results:
        print(f"{'PASS' if gate['passed'] else 'STOP'} {gate['gate']}: {gate['measured']}")
        for item in gate["findings"]:
            print(f"  {item['file']}:{item['line']}: {item['message']}")
    return 0 if all(g["passed"] for g in results) else 1


if __name__ == "__main__":
    sys.exit(main())
