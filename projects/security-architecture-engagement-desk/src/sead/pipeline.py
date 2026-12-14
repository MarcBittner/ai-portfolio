import re

import yaml

SCANNERS = ("codeql", "dependency-review", "trivy", "semgrep", "gitleaks", "snyk", "grype", "osv-scanner", "checkov", "tfsec", "trufflehog")
SHA = re.compile(r"^[0-9a-f]{40}$")
INJECT = re.compile(r"\$\{\{\s*github\.(event\.(issue|pull_request|comment|review|head_commit|pages|discussion)[^}]*|head_ref)\s*\}\}")


def _finding(fid, sev, cicd, where, title, fix):
    return {"id": fid, "severity": sev, "owasp_cicd": cicd, "where": where, "title": title, "fix": fix}


def _steps(job):
    return job.get("steps") or []


def scan(text: str) -> dict:
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError as e:
        return {"ok": False, "error": f"not valid YAML: {str(e).splitlines()[0]}", "findings": []}
    if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict):
        return {"ok": False, "error": "no jobs: section found; paste a GitHub Actions workflow", "findings": []}
    triggers = doc.get("on", doc.get(True, {}))
    names = set(triggers) if isinstance(triggers, (dict, list)) else {triggers}
    findings = []
    perms = doc.get("permissions")
    if perms is None and not any("permissions" in j for j in doc["jobs"].values() if isinstance(j, dict)):
        findings.append(_finding("WF-PERMS", "High", "CICD-SEC-5", "workflow", "No permissions block: the token gets the repository default, often read-write",
                                 "Add `permissions: contents: read` at the top and grant more per job only where needed."))
    elif perms in ("write-all",) or (isinstance(perms, dict) and any(v == "write" for v in perms.values()) and "id-token" not in perms):
        findings.append(_finding("WF-PERMS", "High", "CICD-SEC-5", "workflow", "Workflow-level write permissions apply to every job",
                                 "Move write scopes to the single job that needs them."))
    has_scan = False
    for jname, job in doc["jobs"].items():
        if not isinstance(job, dict):
            continue
        runs_on = str(job.get("runs-on", ""))
        if "self-hosted" in runs_on and names & {"pull_request", "pull_request_target"}:
            findings.append(_finding("WF-RUNNER", "High", "CICD-SEC-7", f"job {jname}", "Pull-request code runs on a self-hosted runner",
                                     "Use hosted runners for untrusted code, or ephemeral runners with no network path to internal systems."))
        for i, step in enumerate(_steps(job), 1):
            where = f"job {jname}, step {i}"
            uses = step.get("uses")
            if uses and not uses.startswith("./") and not uses.startswith("docker://"):
                ref = uses.split("@", 1)[1] if "@" in uses else ""
                if any(s in uses.lower() for s in SCANNERS):
                    has_scan = True
                if not SHA.match(ref):
                    third = not uses.startswith("actions/")
                    findings.append(_finding("WF-PIN", "High" if third else "Low", "CICD-SEC-3", where,
                                             f"{uses} is pinned to a tag or branch, which its owner can move" + ("" if third else " (first-party action)"),
                                             "Pin to the full commit SHA and let a dependency bot propose updates."))
                if uses.startswith("actions/checkout") and "pull_request_target" in names:
                    ref_in = str((step.get("with") or {}).get("ref", ""))
                    if "head" in ref_in:
                        findings.append(_finding("WF-PPE", "Critical", "CICD-SEC-4", where, "pull_request_target checks out the pull request's own code with secrets in scope",
                                                 "Use pull_request for untrusted code, or split into an unprivileged build and a separate workflow that only reads its artifact."))
            run = step.get("run")
            if run:
                if any(s in run.lower() for s in SCANNERS):
                    has_scan = True
                if INJECT.search(run):
                    findings.append(_finding("WF-INJECT", "Critical", "CICD-SEC-4", where, "Untrusted event text is expanded straight into a shell script",
                                             "Pass it through an env: variable and quote it in the script."))
                if re.search(r"curl[^|\n]*\|\s*(sudo\s+)?(ba)?sh", run):
                    findings.append(_finding("WF-CURLSH", "High", "CICD-SEC-3", where, "A downloaded script is piped straight into a shell",
                                             "Download, verify a checksum or signature, then run."))
            env = " ".join(str(v) for v in (step.get("env") or {}).values()) + " " + " ".join(str(v) for v in (step.get("with") or {}).values())
            if re.search(r"secrets\.(AWS_SECRET_ACCESS_KEY|AWS_ACCESS_KEY_ID|AZURE_CLIENT_SECRET|GCP_SA_KEY|GOOGLE_CREDENTIALS)", env):
                findings.append(_finding("WF-LONGKEY", "High", "CICD-SEC-6", where, "A long-lived cloud key is stored as a repository secret",
                                         "Use OIDC federation so the job gets a short-lived token; add `id-token: write` to that job only."))
    if not has_scan:
        findings.append(_finding("WF-SCAN", "Medium", "CICD-SEC-1", "workflow", "No code, dependency or secret scanning step",
                                 "Add a dependency-review step on pull requests and a code scanner on the default branch; fail above an agreed severity."))
    seen = set()
    unique = []
    for f in findings:
        key = (f["id"], f["where"], f["title"])
        if key not in seen:
            seen.add(key)
            unique.append(f)
    order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
    unique.sort(key=lambda f: (order[f["severity"]], f["id"], f["where"]))
    verdict = "BLOCK" if any(f["severity"] in ("Critical", "High") for f in unique) else "PASS WITH NOTES" if unique else "PASS"
    return {"ok": True, "verdict": verdict, "findings": unique}


SAMPLE_BAD = """name: deploy
on:
  pull_request_target:
  push:
    branches: [main]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - uses: thirdparty/deploy-action@v2
      - run: echo "Building ${{ github.event.pull_request.title }}"
      - run: curl -s https://example.invalid/install.sh | bash
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
"""

SAMPLE_GOOD = """name: ci
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@692973e3d937129bcbf40652eb9f2f61becf3332
      - uses: actions/dependency-review-action@5a2ce3f5b92ee19cbb1541a4984c76d921601d7c
      - uses: github/codeql-action/analyze@7b98e1a5d1f19a3e1b0c6d7b6a0a5d4c3b2a1f09
      - run: make test
  deploy:
    needs: build
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      id-token: write
      contents: read
    steps:
      - uses: aws-actions/configure-aws-credentials@e3dd6a429d7300a6a4c196c26e071d42e0343502
        with:
          role-to-assume: arn:aws:iam::111111111111:role/deploy
          aws-region: us-east-1
"""
