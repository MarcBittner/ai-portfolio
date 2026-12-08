"""Deterministic checks and fixes. Each rule returns findings; each fixable finding carries a
function that rewrites the files. The model never decides what is a finding or what the fix is."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

Files = dict[str, str]
WEIGHT = {"critical": 25, "high": 12, "medium": 6, "low": 2}
PILLARS = ("security", "reliability", "cost", "delivery", "observability")
RUNS_PER_WEEK = 120

# approximate on-demand list prices, USD per hour; bundled so the demo needs no cloud account
HOURLY = {"m5.large": 0.096, "m5.xlarge": 0.192, "m5.2xlarge": 0.384, "m5.4xlarge": 0.768,
          "r5.large": 0.126, "r5.2xlarge": 0.504, "c5.xlarge": 0.17, "c5.4xlarge": 0.68,
          "db.m5.large": 0.171, "db.t3.medium": 0.068}
DOWNSIZE = {"m5.4xlarge": "m5.xlarge", "r5.2xlarge": "r5.large", "c5.4xlarge": "c5.xlarge",
            "m5.2xlarge": "m5.large"}
# synthetic commit ids: a real run would resolve these from the action's repository
PIN = {"hashicorp/setup-terraform@v3": "a" * 40, "aquasecurity/trivy-action@master": "b" * 40,
       "docker/build-push-action@v5": "c" * 40, "peter-evans/create-pull-request@v6": "d" * 40}
BASE_TAG = {"node": "20.11-slim", "python": "3.12-slim", "golang": "1.22-alpine"}
CACHE_FOR = {"actions/setup-node": ("npm", 2.5), "actions/setup-python": ("pip", 1.5)}
WINDOW_PORTS = {22, 3389, 5432, 3306, 6379, 9200}


@dataclass
class Rule:
    id: str
    pillar: str
    severity: str
    effort: int
    title: str
    meaning: str


@dataclass
class Finding:
    rule: str
    file: str
    line: int
    facts: dict
    fix: Callable[[Files], Files] | None = field(default=None, repr=False)
    usd_month: float = 0.0
    minutes_week: float = 0.0

    @property
    def id(self) -> str:
        return f"{self.rule}:{self.file}:{self.line}"


RULES: dict[str, Rule] = {r.id: r for r in [
    Rule("SG-ADMIN-OPEN", "security", "critical", 1, "Admin or database port open to the internet",
         "Anyone on the internet can reach a login or data port."),
    Rule("S3-PUBLIC", "security", "critical", 1, "Storage bucket readable by anyone",
         "Objects can be listed or read without credentials."),
    Rule("IAM-WILDCARD", "security", "high", 2, "IAM policy allows every action",
         "A leaked credential can do anything in the account."),
    Rule("GCP-FW-OPEN", "security", "critical", 1, "GCP firewall exposes an admin port to the internet",
         "SSH or RDP is reachable from any address."),
    Rule("AZ-STORAGE", "security", "high", 1, "Azure storage account allows public or plain-HTTP access",
         "Blobs can be public, or traffic is not forced onto TLS."),
    Rule("COST-OVERSIZED", "cost", "medium", 1, "Non-production instance is oversized",
         "A staging or dev machine costs as much as a production one."),
    Rule("COST-NO-TAG", "cost", "medium", 1, "Resource has no cost-center tag",
         "The bill cannot be split by team, so nobody owns the spend."),
    Rule("DB-NO-BACKUP", "reliability", "high", 1, "Database has automated backups switched off",
         "A bad deploy or deletion cannot be undone."),
    Rule("DB-SINGLE-AZ", "reliability", "medium", 2, "Production database runs in one zone",
         "A zone outage takes the database down."),
    Rule("GHA-UNPINNED", "security", "high", 1, "Third-party action pinned to a moving tag",
         "A compromised tag runs attacker code with the repository's secrets."),
    Rule("GHA-PRT", "security", "critical", 1, "Workflow runs pull-request code with write access",
         "A forked pull request can run code with the repository's secrets."),
    Rule("GHA-SECRET-ECHO", "security", "high", 1, "Workflow prints a secret",
         "The secret is written to build logs."),
    Rule("GHA-PERMS", "security", "medium", 1, "Workflow token has default permissions",
         "The job token is broader than any step needs."),
    Rule("GHA-NO-CACHE", "delivery", "medium", 1, "Dependency install is not cached",
         "Every run downloads the same packages again."),
    Rule("DOCKER-ROOT", "security", "high", 1, "Container runs as root",
         "A code-execution bug starts with full privileges in the container."),
    Rule("DOCKER-LATEST", "reliability", "medium", 1, "Base image is not pinned",
         "Two builds of the same commit can produce different images."),
    Rule("DOCKER-CURL-SH", "security", "high", 2, "Build pipes a download into a shell",
         "Whatever the server returns that day runs during the build."),
    Rule("DOCKER-SECRET-ARG", "security", "high", 2, "Secret passed as a build argument or ENV",
         "The value stays in the image layers."),
    Rule("K8S-PRIVILEGED", "security", "critical", 1, "Container runs privileged",
         "The container can reach the host."),
    Rule("K8S-NO-LIMITS", "reliability", "medium", 1, "Workload has no resource limits",
         "One noisy pod can starve its neighbours."),
    Rule("K8S-NO-PROBE", "reliability", "medium", 1, "Workload has no readiness probe",
         "Traffic is sent to pods that are not ready."),
    Rule("OBS-NO-ALERTS", "observability", "high", 2, "Production service has no alert rules",
         "An outage is found by customers first."),
]}


def _lines(text: str) -> list[str]:
    return text.split("\n")


def _join(lines: list[str]) -> str:
    return "\n".join(lines)


def _sub_line(path: str, n: int, old: str, new: str) -> Callable[[Files], Files]:
    def go(files: Files) -> Files:
        ls = _lines(files[path])
        ls[n - 1] = ls[n - 1].replace(old, new)
        return {**files, path: _join(ls)}
    return go


def _insert_after(path: str, n: int, new_lines: list[str]) -> Callable[[Files], Files]:
    def go(files: Files) -> Files:
        ls = _lines(files[path])
        return {**files, path: _join(ls[:n] + new_lines + ls[n:])}
    return go


def tf_blocks(text: str):
    """Yield (type, name, first_line, last_line) for top-level resource blocks, 1-based."""
    ls = _lines(text)
    i = 0
    while i < len(ls):
        m = re.match(r'resource\s+"([^"]+)"\s+"([^"]+)"\s*\{', ls[i])
        if m:
            depth = ls[i].count("{") - ls[i].count("}")
            j = i
            while depth > 0 and j + 1 < len(ls):
                j += 1
                depth += ls[j].count("{") - ls[j].count("}")
            yield m.group(1), m.group(2), i + 1, j + 1
            i = j
        i += 1


def _attr(ls: list[str], a: int, b: int, name: str):
    pat = re.compile(rf'^\s*{name}\s*=\s*(.+?)\s*$')
    for k in range(a - 1, b):
        m = pat.match(ls[k])
        if m:
            return k + 1, m.group(1).strip('"')
    return None


def _env_of(ls: list[str], a: int, b: int) -> str:
    for k in range(a - 1, b):
        m = re.search(r'(?:Environment|environment|env)\s*=\s*"([^"]+)"', ls[k])
        if m:
            return m.group(1).lower()
    return ""


def check_terraform(path: str, text: str) -> list[Finding]:
    out: list[Finding] = []
    ls = _lines(text)
    for rtype, name, a, b in tf_blocks(text):
        addr = f"{rtype}.{name}"
        env = _env_of(ls, a, b)
        if rtype == "aws_security_group":
            k = a
            while k <= b:
                if re.match(r"\s*ingress\s*\{", ls[k - 1]):
                    depth, e = 0, k
                    while e <= b:
                        depth += ls[e - 1].count("{") - ls[e - 1].count("}")
                        if depth == 0:
                            break
                        e += 1
                    port = _attr(ls, k, e, "from_port")
                    cidr = next((q for q in range(k, e + 1) if "0.0.0.0/0" in ls[q - 1]), None)
                    if port and cidr and int(port[1]) in WINDOW_PORTS:
                        out.append(Finding("SG-ADMIN-OPEN", path, cidr, {"resource": addr, "port": int(port[1]),
                                    "cidr": "0.0.0.0/0"}, _sub_line(path, cidr, "0.0.0.0/0", "10.20.0.0/16")))
                    k = e
                k += 1
        elif rtype == "aws_s3_bucket_public_access_block":
            for key in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"):
                got = _attr(ls, a, b, key)
                if got and got[1] == "false":
                    out.append(Finding("S3-PUBLIC", path, got[0], {"resource": addr, "setting": key},
                                       _sub_line(path, got[0], "false", "true")))
        elif rtype in ("aws_s3_bucket", "aws_s3_bucket_acl"):
            got = _attr(ls, a, b, "acl")
            if got and got[1] in ("public-read", "public-read-write"):
                out.append(Finding("S3-PUBLIC", path, got[0], {"resource": addr, "acl": got[1]},
                                   _sub_line(path, got[0], got[1], "private")))
        elif rtype in ("aws_iam_policy", "aws_iam_role_policy"):
            for k in range(a, b + 1):
                if re.search(r'Action"?\s*[:=]\s*"\*"', ls[k - 1]):
                    out.append(Finding("IAM-WILDCARD", path, k, {"resource": addr, "action": "*"},
                               _sub_line(path, k, '"*"', '["s3:GetObject", "s3:PutObject"]')))
        elif rtype == "google_compute_firewall":
            cidr = next((q for q in range(a, b + 1) if "0.0.0.0/0" in ls[q - 1] and "source_ranges" in ls[q - 1]), None)
            ports = re.findall(r'"(\d+)"', " ".join(ls[a - 1:b]))
            if cidr and any(int(p) in (22, 3389) for p in ports):
                out.append(Finding("GCP-FW-OPEN", path, cidr, {"resource": addr, "port": next(
                    int(p) for p in ports if int(p) in (22, 3389)), "cidr": "0.0.0.0/0"},
                    _sub_line(path, cidr, "0.0.0.0/0", "35.235.240.0/20")))
        elif rtype == "azurerm_storage_account":
            for key, bad, good in (("allow_nested_items_to_be_public", "true", "false"),
                                   ("enable_https_traffic_only", "false", "true")):
                got = _attr(ls, a, b, key)
                if got and got[1] == bad:
                    out.append(Finding("AZ-STORAGE", path, got[0], {"resource": addr, "setting": key},
                                       _sub_line(path, got[0], bad, good)))
        elif rtype == "aws_instance":
            got = _attr(ls, a, b, "instance_type")
            if got and env in ("staging", "dev", "test") and got[1] in DOWNSIZE:
                small = DOWNSIZE[got[1]]
                usd = round((HOURLY[got[1]] - HOURLY[small]) * 730, 2)
                out.append(Finding("COST-OVERSIZED", path, got[0], {"resource": addr, "environment": env,
                            "from": got[1], "to": small}, _sub_line(path, got[0], got[1], small), usd_month=usd))
        elif rtype == "aws_db_instance":
            got = _attr(ls, a, b, "backup_retention_period")
            if got and got[1] == "0":
                out.append(Finding("DB-NO-BACKUP", path, got[0], {"resource": addr, "retention_days": 0},
                                   _sub_line(path, got[0], "0", "7")))
            multi = _attr(ls, a, b, "multi_az")
            if multi and multi[1] == "false" and env in ("prod", "production"):
                cls = (_attr(ls, a, b, "instance_class") or (0, "db.m5.large"))[1]
                out.append(Finding("DB-SINGLE-AZ", path, multi[0], {"resource": addr, "instance_class": cls},
                                   _sub_line(path, multi[0], "false", "true"),
                                   usd_month=-round(HOURLY.get(cls, 0.171) * 730, 2)))
        if rtype in ("aws_instance", "aws_db_instance", "aws_s3_bucket") and "CostCenter" not in "\n".join(ls[a - 1:b]):
            tags = next((q for q in range(a, b + 1) if re.match(r"\s*tags\s*=\s*\{", ls[q - 1])), None)
            if tags:
                fix = _insert_after(path, tags, ['    CostCenter = "platform"'])
            else:
                fix = _insert_after(path, a, ['  tags = { CostCenter = "platform" }'])
            out.append(Finding("COST-NO-TAG", path, a, {"resource": addr}, fix))
    return out


def check_workflow(path: str, text: str) -> list[Finding]:
    out: list[Finding] = []
    ls = _lines(text)
    if "pull_request_target" in text and re.search(r"ref:\s*\$\{\{\s*github\.event\.pull_request\.head", text):
        n = next(i for i, ln in enumerate(ls, 1) if "pull_request_target" in ln)
        out.append(Finding("GHA-PRT", path, n, {"trigger": "pull_request_target"},
                           _sub_line(path, n, "pull_request_target", "pull_request")))
    for n, ln in enumerate(ls, 1):
        m = re.search(r"uses:\s*([\w.-]+/[\w./-]+)@([\w.-]+)", ln)
        if m:
            owner, ref = m.group(1).split("/")[0], m.group(2)
            if owner not in ("actions", "github") and not re.fullmatch(r"[0-9a-f]{40}", ref):
                key = f"{m.group(1)}@{ref}"
                fix = _sub_line(path, n, f"@{ref}", f"@{PIN[key]}") if key in PIN else None
                out.append(Finding("GHA-UNPINNED", path, n, {"action": m.group(1), "ref": ref}, fix))
            act = m.group(1)
            if act in CACHE_FOR and "cache:" not in " ".join(ls[n:n + 6]):
                tool, minutes = CACHE_FOR[act]
                w = next((q for q in range(n + 1, min(n + 4, len(ls)) + 1) if ls[q - 1].strip() == "with:"), None)
                indent = len(ln) - len(ln.lstrip())
                if w:
                    fix = _insert_after(path, w, [" " * (len(ls[w - 1]) - len(ls[w - 1].lstrip()) + 2) + f"cache: {tool}"])
                else:
                    fix = _insert_after(path, n, [" " * indent + "with:", " " * (indent + 2) + f"cache: {tool}"])
                out.append(Finding("GHA-NO-CACHE", path, n, {"action": act, "cache": tool, "minutes_per_run": minutes,
                            "runs_per_week": RUNS_PER_WEEK}, fix, minutes_week=round(minutes * RUNS_PER_WEEK, 1)))
        if "secrets." in ln and re.search(r"\becho\b", ln):
            def drop(files: Files, p=path, k=n) -> Files:
                rows = _lines(files[p])
                del rows[k - 1]
                return {**files, p: _join(rows)}
            out.append(Finding("GHA-SECRET-ECHO", path, n, {"step": "run"}, drop))
    if not re.search(r"^permissions:", text, re.M):
        jobs = next((i for i, ln in enumerate(ls, 1) if ln.startswith("jobs:")), None)
        if jobs:
            out.append(Finding("GHA-PERMS", path, jobs, {"default": "write-all"},
                               _insert_after(path, jobs - 1, ["permissions:", "  contents: read", ""])))
    return out


def check_dockerfile(path: str, text: str) -> list[Finding]:
    out: list[Finding] = []
    ls = _lines(text)
    for n, ln in enumerate(ls, 1):
        m = re.match(r"FROM\s+([\w./-]+)(?::([\w.-]+))?(\s+AS\s+\w+)?\s*$", ln, re.I)
        if m and m.group(2) in (None, "latest"):
            img = m.group(1)
            new = f"{img}:{BASE_TAG[img]}" if img in BASE_TAG else None
            old = f"{img}:latest" if m.group(2) else img
            out.append(Finding("DOCKER-LATEST", path, n, {"image": img, "tag": m.group(2) or "none"},
                               _sub_line(path, n, old, new) if new else None))
        if re.search(r"curl[^|]*\|\s*(sudo\s+)?(ba)?sh", ln):
            out.append(Finding("DOCKER-CURL-SH", path, n, {"step": "build"}))
        if re.match(r"(ARG|ENV)\s+\w*(TOKEN|SECRET|PASSWORD|API_KEY)\w*", ln, re.I):
            out.append(Finding("DOCKER-SECRET-ARG", path, n, {"step": "build"}))
    if not any(ln.upper().startswith("USER ") for ln in ls) and any(ln.upper().startswith("FROM") for ln in ls):
        last = max((i for i, ln in enumerate(ls, 1) if re.match(r"(CMD|ENTRYPOINT)\b", ln)), default=len(ls))
        out.append(Finding("DOCKER-ROOT", path, last, {"user": "root"}, _insert_after(path, last - 1, ["USER 10001"])))
    return out


def check_k8s(path: str, text: str) -> list[Finding]:
    out: list[Finding] = []
    if not re.search(r"^kind:\s*Deployment", text, re.M):
        return out
    ls = _lines(text)
    for n, ln in enumerate(ls, 1):
        if re.match(r"\s*privileged:\s*true", ln):
            out.append(Finding("K8S-PRIVILEGED", path, n, {"container": "first"}, _sub_line(path, n, "true", "false")))
    img = next((i for i, ln in enumerate(ls, 1) if re.match(r"\s*image:\s*\S+", ln)), None)
    if img:
        ind = " " * (len(ls[img - 1]) - len(ls[img - 1].lstrip()))
        if "limits:" not in text:
            out.append(Finding("K8S-NO-LIMITS", path, img, {"container": "first"}, _insert_after(path, img, [
                ind + "resources:", ind + "  requests: {cpu: 100m, memory: 128Mi}",
                ind + "  limits: {cpu: 500m, memory: 256Mi}"])))
        if "readinessProbe:" not in text:
            port = re.search(r"containerPort:\s*(\d+)", text)
            p = port.group(1) if port else "8080"
            out.append(Finding("K8S-NO-PROBE", path, img, {"container": "first", "port": int(p)}, _insert_after(path, img, [
                ind + "readinessProbe:", ind + f"  httpGet: {{path: /health, port: {p}}}"])))
    return out


ALERTS = """groups:
- name: slo
  rules:
  - alert: ErrorBudgetFastBurn
    expr: sum(rate(http_requests_total{code=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > 14.4 * 0.001
    for: 2m
    labels: {severity: page}
  - alert: ErrorBudgetSlowBurn
    expr: sum(rate(http_requests_total{code=~"5.."}[6h])) / sum(rate(http_requests_total[6h])) > 6 * 0.001
    for: 15m
    labels: {severity: ticket}
"""


def check_observability(files: Files) -> list[Finding]:
    prod = next((p for p, t in sorted(files.items()) if re.search(r"^kind:\s*Deployment", t, re.M)
                 and re.search(r"(environment|env):\s*prod", t)), None)
    has_alerts = any(re.search(r"^\s*-?\s*alert:", t, re.M) for t in files.values())
    if prod and not has_alerts:
        def add(fs: Files) -> Files:
            return {**fs, "monitoring/alerts.yml": ALERTS}
        return [Finding("OBS-NO-ALERTS", prod, 1, {"slo": 99.9, "alerts": 2}, add)]
    return []


def kind_of(path: str) -> str:
    base = path.rsplit("/", 1)[-1].lower()
    if base.endswith(".tf"):
        return "terraform"
    if ".github/workflows/" in path and base.endswith((".yml", ".yaml")):
        return "workflow"
    if base == "dockerfile" or base.startswith("dockerfile."):
        return "dockerfile"
    if base.endswith((".yml", ".yaml")):
        return "k8s"
    return "other"


CHECKERS = {"terraform": check_terraform, "workflow": check_workflow, "dockerfile": check_dockerfile, "k8s": check_k8s}


def scan(files: Files) -> list[Finding]:
    found: list[Finding] = []
    for path in sorted(files):
        fn = CHECKERS.get(kind_of(path))
        if fn:
            found += fn(path, files[path])
    return found + check_observability(files)
