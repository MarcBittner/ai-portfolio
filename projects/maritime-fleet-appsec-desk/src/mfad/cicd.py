"""CI/CD security tooling: scanner results before and after tuning, the blocking gate, and workflow review.

The scanner results are a labelled model of one pull request: each item is a real weakness or a look-alike,
each tuning step changes which items a tool reports. The gate and the precision/recall table are computed
from that model, so every number can be traced to an item.
"""

from __future__ import annotations

import re
from typing import Any

from . import samples

KNOBS: list[dict[str, str]] = [
    {"id": "sast_authz_query", "label": "Add the custom CodeQL-style query pack for authorization and token checks",
     "tool": "sast"},
    {"id": "sast_sanitizers", "label": "Teach the SAST rules about module constants and bound parameters",
     "tool": "sast"},
    {"id": "sast_path_filters", "label": "Exclude test fixtures from the production scan path", "tool": "sast"},
    {"id": "sast_route_scope", "label": "Classify public liveness routes so they are not authz findings", "tool": "sast"},
    {"id": "secrets_fleet_pattern", "label": "Add the fleet device-token and signing-key patterns", "tool": "secrets"},
    {"id": "secrets_docs_exclude", "label": "Ignore placeholder values in setup docs", "tool": "secrets"},
    {"id": "sca_index_policy", "label": "Flag unpinned extra package indexes in the dependency policy", "tool": "sca"},
    {"id": "sca_dev_scope", "label": "Mark dev-only dependencies non-blocking for production", "tool": "sca"},
    {"id": "dast_auth_scan", "label": "Run the authenticated API scan from the OpenAPI spec with a scope allow-list",
     "tool": "dast"},
    {"id": "gate_block", "label": "Promote the tuned pipeline to block on critical and high findings", "tool": "gate"},
]

TOOLS = [
    {"id": "sast", "name": "SAST / static analysis (CodeQL-style query pack)"},
    {"id": "secrets", "name": "Secret scanning"},
    {"id": "sca", "name": "SCA / dependency and supply-chain review"},
    {"id": "dast", "name": "DAST / authenticated API scan"},
]

_LINE = {
    "sql": samples.line_of("services/voyage_plan/api.py", 'return {"rows": conn.execute(sql).fetchall()}'),
    "export": samples.line_of("services/voyage_plan/api.py", "return FileResponse(path)"),
    "boli": samples.line_of("services/voyage_plan/api.py", 'row = conn.execute("SELECT id, fleet, name, route'),
    "health": samples.line_of("services/voyage_plan/api.py", "def health():"),
    "constant": samples.line_of("services/voyage_plan/api.py", "conn.execute(MODEL_QUERY)"),
    "ssrf": samples.line_of("services/fleet_command/relay.py", "resp = requests.post(url"),
    "cmd": samples.line_of("services/fleet_command/relay.py", "result = subprocess.run(cmd, shell=True"),
    "jwt": samples.line_of("services/fleet_command/relay.py", "return jwt.decode(token"),
    "key": samples.line_of("services/fleet_command/relay.py", "SIGNING_KEY = "),
    "pickle": samples.line_of("services/telemetry_ingest/ingest.py", "batch = pickle.loads(body)"),
    "tls": samples.line_of("edge_agent/sync.py", "verify=False"),
    "token": samples.line_in(samples.SETTINGS_SOURCE, "DEVICE_TOKEN = "),
    "index": samples.line_in(samples.REQUIREMENTS, "--extra-index-url"),
    "docs": samples.line_in(samples.DOCS_SETUP, "your_token_here"),
    "fixture": samples.line_in(samples.FIXTURE_SOURCE, 'run(["echo"'),
}


def _item(**kw: Any) -> dict[str, Any]:
    base = {"baseline": False, "found_by": None, "removed_by": None, "reason": "", "file": "", "line": 0,
            "package": "", "scope": "", "truth": True}
    out = {**base, **kw}
    if "cls" in out:
        out["class"] = out.pop("cls")
    return out


SCAN_ITEMS: list[dict[str, Any]] = [
    # Static analysis
    _item(id="SAST-01", tool="sast", truth=True, cls="sql_injection", asset="voyage-plan-api", severity="High",
          title="SQL built from a request parameter", file="services/voyage_plan/api.py", line=_LINE["sql"],
          baseline=True),
    _item(id="SAST-02", tool="sast", truth=True, cls="path_traversal", asset="voyage-plan-api", severity="Medium",
          title="File path joined from a request parameter", file="services/voyage_plan/api.py", line=_LINE["export"],
          baseline=True),
    _item(id="SAST-03", tool="sast", truth=True, cls="ssrf", asset="fleet-command-api", severity="High",
          title="Outbound request to a caller-supplied URL", file="services/fleet_command/relay.py", line=_LINE["ssrf"],
          baseline=True),
    _item(id="SAST-04", tool="sast", truth=True, cls="command_injection", asset="fleet-command-api", severity="High",
          title="Shell command built from a request parameter", file="services/fleet_command/relay.py",
          line=_LINE["cmd"], baseline=True),
    _item(id="SAST-05", tool="sast", truth=True, cls="unsafe_deserialization", asset="telemetry-ingest-api",
          severity="Critical", title="Untrusted request body passed to pickle",
          file="services/telemetry_ingest/ingest.py", line=_LINE["pickle"], baseline=True),
    _item(id="SAST-06", tool="sast", truth=True, cls="tls_verify_off", asset="edge-agent", severity="Medium",
          title="TLS certificate verification disabled", file="edge_agent/sync.py", line=_LINE["tls"], baseline=True),
    _item(id="SAST-07", tool="sast", truth=True, cls="missing_object_authz", asset="voyage-plan-api", severity="High",
          title="Route reads a voyage without a fleet ownership check", file="services/voyage_plan/api.py",
          line=_LINE["boli"], found_by="sast_authz_query"),
    _item(id="SAST-08", tool="sast", truth=True, cls="broken_jwt", asset="fleet-command-api", severity="Critical",
          title="Token signature verification disabled", file="services/fleet_command/relay.py", line=_LINE["jwt"],
          found_by="sast_authz_query"),
    _item(id="SAST-FP1", tool="sast", truth=False, cls="command_injection", asset="tests/fixtures",
          severity="Medium", title="subprocess call in source", file="tests/fixtures/sample.py",
          line=_LINE["fixture"], baseline=True, removed_by="sast_path_filters",
          reason="constant argv list in a test fixture"),
    _item(id="SAST-FP2", tool="sast", truth=False, cls="sql_injection", asset="voyage-plan-api", severity="High",
          title="SQL string passed to execute", file="services/voyage_plan/api.py", line=_LINE["constant"],
          baseline=True, removed_by="sast_sanitizers", reason="query is a module constant, not request-derived"),
    _item(id="SAST-FP3", tool="sast", truth=False, cls="missing_object_authz", asset="voyage-plan-api",
          severity="High", title="Route without an authorization call", file="services/voyage_plan/api.py",
          line=_LINE["health"], baseline=True, removed_by="sast_route_scope",
          reason="public liveness route with no input and no data"),
    # Secret scanning
    _item(id="SEC-01", tool="secrets", truth=True, cls="hardcoded_secret", asset="fleet-command-api",
          severity="Critical", title="Fleet signing key in source", file="services/fleet_command/relay.py",
          line=_LINE["key"], found_by="secrets_fleet_pattern"),
    _item(id="SEC-02", tool="secrets", truth=True, cls="hardcoded_secret", asset="fleet-command-api",
          severity="Critical", title="Fleet device token in settings", file="config/settings.py",
          line=_LINE["token"], found_by="secrets_fleet_pattern"),
    _item(id="SEC-FP1", tool="secrets", truth=False, cls="hardcoded_secret", asset="docs", severity="Medium",
          title="Token-shaped string found", file="docs/setup.md", line=_LINE["docs"], baseline=True,
          removed_by="secrets_docs_exclude", reason="placeholder value in setup docs"),
    # SCA
    _item(id="SCA-01", tool="sca", truth=True, cls="vulnerable_dependency", asset="fleet-services",
          severity="Critical", title="ais-parser 1.2.0: critical advisory CVE-2026-4412, fixed in 1.2.4, 45 days past the 30-day patch SLA",
          file="requirements.txt", line=3, package="ais-parser==1.2.0", baseline=True),
    _item(id="SCA-02", tool="sca", truth=True, cls="dependency_confusion", asset="fleet-services", severity="High",
          title="Unpinned extra package index in requirements", file="requirements.txt", line=_LINE["index"],
          found_by="sca_index_policy"),
    _item(id="SCA-FP1", tool="sca", truth=False, cls="vulnerable_dependency", asset="dev-only", severity="Medium",
          title="pytest-helper 0.9.0: medium advisory", file="requirements.txt", line=5, package="pytest-helper==0.9.0",
          scope="dev", baseline=True, removed_by="sca_dev_scope",
          reason="dev-only test helper, not present in the runtime image"),
    # DAST
    _item(id="DAST-01", tool="dast", truth=True, cls="sql_injection", asset="voyage-plan-api", severity="High",
          title="SQL injection on /voyages/search", file="GET /voyages/search", found_by="dast_auth_scan"),
    _item(id="DAST-02", tool="dast", truth=True, cls="path_traversal", asset="voyage-plan-api", severity="Medium",
          title="Path traversal on /voyages/export", file="GET /voyages/export", found_by="dast_auth_scan"),
    _item(id="DAST-03", tool="dast", truth=True, cls="ssrf", asset="fleet-command-api", severity="High",
          title="SSRF on /commands/notify", file="POST /commands/notify", found_by="dast_auth_scan"),
    _item(id="DAST-04", tool="dast", truth=True, cls="unsafe_deserialization", asset="telemetry-ingest-api",
          severity="Critical", title="Pickle body accepted on /telemetry/import", file="POST /telemetry/import",
          found_by="dast_auth_scan"),
    _item(id="DAST-05", tool="dast", truth=True, cls="missing_object_authz", asset="voyage-plan-api",
          severity="High", title="Cross-fleet voyage read on /voyages/{id}", file="GET /voyages/{id}",
          found_by="dast_auth_scan"),
]

SEVERITY_WEIGHT = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}


def _reported(item: dict[str, Any], tuning: dict[str, bool]) -> bool:
    on = bool(item["baseline"])
    if item["found_by"]:
        on = bool(tuning.get(item["found_by"], False))
    if item["removed_by"] and tuning.get(item["removed_by"], False):
        on = False
    return on


def _metrics(items: list[dict[str, Any]]) -> dict[str, Any]:
    tp = sum(1 for i in items if i["reported"] and i["truth"])
    fp = sum(1 for i in items if i["reported"] and not i["truth"])
    fn = sum(1 for i in items if not i["reported"] and i["truth"])
    precision = round(tp / (tp + fp), 3) if tp + fp else (1.0 if fn == 0 else 1.0)
    recall = round(tp / (tp + fn), 3) if tp + fn else 1.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": precision, "recall": recall}


def scan(tuning: dict[str, bool] | None = None) -> dict[str, Any]:
    tuning = {k: bool((tuning or {}).get(k, False)) for k in [k["id"] for k in KNOBS]}
    items: list[dict[str, Any]] = []
    for item in SCAN_ITEMS:
        reported = _reported(item, tuning)
        if reported and item["truth"]:
            status = "reported"
        elif reported and not item["truth"]:
            status = "false-positive"
        elif not reported and item["truth"]:
            status = "missed"
        else:
            status = "not-reported"
        items.append({**item, "reported": reported, "status": status})
    by_tool = {}
    for tool in TOOLS:
        subset = [i for i in items if i["tool"] == tool["id"]]
        by_tool[tool["id"]] = {"name": tool["name"], **_metrics(subset), "reported": sum(i["reported"] for i in subset),
                               "items": len(subset)}
    overall = _metrics(items)
    reported = [i for i in items if i["reported"]]
    blocking = [i for i in reported if i["severity"] in ("Critical", "High")]
    gate_on = bool(tuning.get("gate_block"))
    if not gate_on:
        gate = {"verdict": "PASS", "mode": "report-only",
                "summary": f"Report-only: the pipeline passes with {len(blocking)} high or critical findings not blocking.",
                "blocking": []}
    elif blocking:
        gate = {"verdict": "BLOCK", "mode": "blocking",
                "summary": f"Blocked by the security gate: {len(blocking)} critical or high findings: "
                           + "; ".join(f"{i['tool']} {i['title']}" for i in blocking[:4]),
                "blocking": [{"id": i["id"], "tool": i["tool"], "title": i["title"], "severity": i["severity"]}
                             for i in blocking]}
    else:
        gate = {"verdict": "PASS", "mode": "blocking",
                "summary": "Blocking gate is on and the change has no critical or high findings.", "blocking": []}
    labels = {k["id"]: k["label"] for k in KNOBS}
    applied = [k for k in [k["id"] for k in KNOBS] if tuning.get(k)]
    return {
        "tuning": tuning, "applied": applied, "knobs": KNOBS, "tools": by_tool, "overall": overall,
        "items": items, "gate": gate,
        "false_positives_cleared": [
            {"id": i["id"], "title": i["title"], "tool": i["tool"], "reason": i["reason"]}
            for i in items if not i["truth"] and not i["reported"]
        ],
        "notes": [labels[k] for k in applied],
    }


# --- workflow review ------------------------------------------------------------------------

WORKFLOW_BASELINE = '''name: fleet-services ci

on:
  pull_request_target:

permissions: write-all

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: Greet the pull request
        run: echo "Thanks ${{ github.event.pull_request.title }}"
      - name: Test
        run: pytest -q
'''

WORKFLOW_HARDENED = '''name: fleet-services security

on:
  pull_request:

permissions:
  contents: read
  security-events: write

jobs:
  codeql:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
        with:
          persist-credentials: false
      - uses: github/codeql-action/init@f37144f6a1e0e3b89e9a6a4f4f8f6a1c2b3d4e5f
        with:
          queries: security-extended,fleet-python-authz
      - uses: github/codeql-action/analyze@f37144f6a1e0e3b89e9a6a4f4f8f6a1c2b3d4e5f
        with:
          category: "/language:python"
  secrets:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
      - uses: gitleaks/gitleaks-action@ff98106e4c7b2bc287b24eaf42907196329070c7
        env:
          GITLEAKS_CONFIG: .gitleaks.toml
  sca:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
      - uses: actions/dependency-review-action@da24556b548a50705dd671f47852072ea4c105d9
        with:
          fail-on-severity: high
      - run: pip-audit -r requirements.txt --strict
  dast:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
      - run: python -m fleet.dast --openapi openapi.json --auth-env DAST_TOKEN --scope dast-scope.txt --fail-on high
'''

WORKFLOW_SAMPLES = {
    "baseline": {"title": "Baseline workflow: inherits PR code and runs no security scans", "workflow": WORKFLOW_BASELINE},
    "hardened": {"title": "Hardened workflow: pinned actions, least privilege, four blocking scans",
                 "workflow": WORKFLOW_HARDENED},
}

COVERAGE = [
    ("SAST / CodeQL static analysis", re.compile(r"codeql|semgrep|\bsast\b", re.I)),
    ("secret scanning", re.compile(r"gitleaks|trufflehog|detect-secrets|secret[\s_-]?scan", re.I)),
    ("SCA / dependency review", re.compile(r"dependency-review|pip-audit|npm audit|trivy|osv-scanner|snyk", re.I)),
    ("authenticated DAST", re.compile(r"\bdast\b|\bzap\b|api-scan", re.I)),
]
USES = re.compile(r"^\s*-?\s*uses:\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+)@(\S+)")
RUN = re.compile(r"^\s*-?\s*(?:run:|script:)\s*(.*)$")
INJECT = re.compile(r"\$\{\{\s*github\.(?:event\.|head_ref)")
SHA = re.compile(r"^[0-9a-f]{40}$")


def review_workflow(text: str) -> dict[str, Any]:
    lines = text.splitlines()
    findings: list[dict[str, Any]] = []

    def add(rule: str, severity: str, line: int, title: str, fix: str) -> None:
        findings.append({"rule": rule, "severity": severity, "line": line, "title": title, "fix": fix,
                         "evidence": lines[line - 1].strip() if 0 < line <= len(lines) else ""})

    for i, raw in enumerate(lines, 1):
        line = raw.split("#", 1)[0]
        if re.search(r"\bpull_request_target\b", line):
            head_line = next((j for j, row in enumerate(lines, 1) if "github.event.pull_request.head" in row), None)
            if head_line:
                add("pull_request_target", "Critical", i,
                    "pull_request_target with a checkout of the pull request's head runs fork code with repository "
                    f"secrets and a write token (line {head_line})",
                    "Use the pull_request trigger, or check out the base branch and never run the PR's code with secrets.")
        m = USES.match(line)
        if m and not SHA.match(m.group(2).strip("\"'")):
            add("unpinned_action", "Medium", i,
                f"action {m.group(1)} is pinned to the mutable ref @{m.group(2).strip(chr(34) + chr(39))}, not a commit SHA",
                "Pin every action to a 40-character commit SHA and update it with a reviewed dependency bump.")
        if re.search(r"^\s*permissions:\s*write-all\s*$", line):
            add("write_all", "Medium", i, "workflow requests write-all token permissions",
                "Declare per-job least-privilege permissions (contents: read, security-events: write where needed).")
        rm = RUN.match(line)
        if rm and INJECT.search(rm.group(1)):
            add("script_injection", "High", i,
                f"untrusted expression interpolated into a run step: {rm.group(1).strip()}",
                "Pass the value through an environment variable instead of interpolating it into the shell script.")

    lower = text.lower()
    for name, rx in COVERAGE:
        if not rx.search(lower):
            add("missing_scan", "Medium", 1, f"no {name} step in the workflow",
                f"Add a {name} job that runs on every pull request and blocks on high findings.")

    findings.sort(key=lambda f: ({"Critical": 0, "High": 1, "Medium": 2, "Low": 3}[f["severity"]], f["line"], f["rule"]))
    crit = sum(f["severity"] == "Critical" for f in findings)
    high = sum(f["severity"] == "High" for f in findings)
    if crit or high:
        verdict = "BLOCK"
    elif findings:
        verdict = "WARN"
    else:
        verdict = "PASS"
    if findings:
        explanation = (f"{verdict}: {len(findings)} workflow findings ({crit} critical, {high} high, "
                       f"{sum(f['severity'] == 'Medium' for f in findings)} medium). First: {findings[0]['title']}.")
    else:
        explanation = "PASS: pinned actions, least privilege, no script injection, and all four scans present."
    return {"findings": findings, "verdict": verdict,
            "counts": {"total": len(findings), "Critical": crit, "High": high,
                       "Medium": sum(f["severity"] == "Medium" for f in findings)},
            "explanation": explanation}


def workflow_samples() -> dict[str, Any]:
    return WORKFLOW_SAMPLES
