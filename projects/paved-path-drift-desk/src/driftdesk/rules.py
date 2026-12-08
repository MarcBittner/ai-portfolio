import json
import re

from driftdesk import redact, units

# rule id -> (severity, category, paved path, what is wrong)
RULES = {
    "iam-wildcard": ("critical", "access", "least-privilege", "policy allows any action or any resource"),
    "iam-primitive-role": ("high", "access", "least-privilege", "project-wide owner or editor role"),
    "iam-public": ("critical", "access", "least-privilege", "anyone on the internet is a member or principal"),
    "oidc-no-subject": ("critical", "access", "workload-identity", "CI federation trusts every repository and branch"),
    "static-key": ("high", "access", "workload-identity", "long-lived access key for a machine"),
    "cluster-admin": ("critical", "access", "least-privilege", "service bound to cluster-admin"),
    "secret-literal": ("critical", "secrets", "secret-store", "secret written into the file"),
    "open-admin-port": ("high", "network", "private-ingress", "admin or database port open to the internet"),
    "public-bucket": ("high", "network", "private-ingress", "storage readable by the public"),
    "edge-open": ("high", "network", "private-ingress", "edge access rule lets everyone in, or TLS to origin is unverified"),
    "privileged-pod": ("high", "runtime", "hardened-service", "container runs privileged or may run as root"),
    "mutable-image": ("medium", "supply-chain", "hardened-service", "image tag can change under you"),
    "unpinned-action": ("medium", "supply-chain", "pinned-pipeline", "third-party CI step not pinned to a commit"),
    "ci-write-all": ("high", "supply-chain", "pinned-pipeline", "pipeline token can write everything"),
    "ci-untrusted-code": ("critical", "supply-chain", "pinned-pipeline", "runs a pull request's code with repository secrets"),
}
WEIGHT = {"critical": 10, "high": 5, "medium": 2}
SLA_DAYS = {"critical": 30, "high": 90, "medium": 180}
ADMIN_PORTS = (22, 3389, 3306, 5432, 6379, 9200)


def _list(v):
    return v if isinstance(v, list) else [] if v is None else [v]


def _dicts(v):
    return [x for x in _list(v) if isinstance(x, dict)]


def _walk(v):
    if isinstance(v, dict):
        yield v
        for x in v.values():
            yield from _walk(x)
    elif isinstance(v, list):
        for x in v:
            yield from _walk(x)


def _statements(body):
    for d in _walk(body):
        yield from _dicts(d.get("Statement")) + _dicts(d.get("statement"))
    for d in _walk(body):
        for key in ("policy", "assume_role_policy"):
            raw = d.get(key)
            if isinstance(raw, str) and raw.lstrip().startswith("{"):
                try:
                    yield from _dicts(json.loads(raw).get("Statement"))
                except (ValueError, AttributeError):
                    continue


def _terraform(u):
    typ, body = u["type"], u["body"]
    for st in _statements(body):
        if str(st.get("Effect", st.get("effect", "Allow"))) != "Allow":
            continue
        actions = _list(st.get("Action", st.get("actions")))
        resources = _list(st.get("Resource", st.get("resources")))
        principal = st.get("Principal", st.get("principals"))
        trust = any("AssumeRole" in str(a) for a in actions)
        if any(a == "*" or str(a).endswith(":*") for a in actions) or ("*" in resources and not trust):
            yield "iam-wildcard"
        if principal == "*" or any("*" in _list(p.get("AWS", p.get("identifiers"))) for p in _dicts(principal)):
            yield "iam-public"
        cond = json.dumps([st.get("Condition"), st.get("condition")])
        if any("WebIdentity" in str(a) for a in actions) and (":sub" not in cond or re.search(r'"repo:\*|"\*"', cond)):
            yield "oidc-no-subject"
    text = json.dumps(body)
    if typ.startswith("google_") and re.search(r'"roles/(owner|editor)"', text):
        yield "iam-primitive-role"
    if re.search(r'"(allUsers|allAuthenticatedUsers)"', text):
        yield "iam-public"
    if typ in ("aws_iam_access_key", "google_service_account_key"):
        yield "static-key"
    egress = {id(e) for d in _walk(body) for e in _dicts(d.get("egress"))}
    for d in _walk(body):
        if id(d) in egress or d.get("direction") == "EGRESS":
            continue
        cidrs = _list(d.get("cidr_blocks")) + _list(d.get("source_ranges")) + _list(d.get("cidr_ipv4"))
        if "0.0.0.0/0" in cidrs and d.get("type") != "egress" and "egress" not in typ and _admin_port(d):
            yield "open-admin-port"
    if str(body.get("acl", "")).startswith("public"):
        yield "public-bucket"
    if typ.startswith("cloudflare_") and (re.search(r'"everyone": true', text) or body.get("ssl") in ("flexible", "off")
                                          or any(s.get("ssl") in ("flexible", "off") for s in _dicts(body.get("settings")))):
        yield "edge-open"


def _admin_port(d):
    for allow in _dicts(d.get("allow")):
        ports = _list(allow.get("ports"))
        if not ports or any(str(p) in map(str, ADMIN_PORTS) for p in ports):
            return True
    try:
        lo, hi = int(d["from_port"]), int(d.get("to_port", d["from_port"]))
    except (KeyError, TypeError, ValueError):
        return False
    return str(d.get("protocol")) == "-1" or any(lo <= p <= hi for p in ADMIN_PORTS)


def _kubernetes(u):
    body = u["body"]
    if u["type"] in ("ClusterRoleBinding", "RoleBinding") and (body.get("roleRef") or {}).get("name") == "cluster-admin":
        yield "cluster-admin"
    if u["type"] in ("ClusterRole", "Role"):
        for r in _dicts(body.get("rules")):
            if "*" in _list(r.get("verbs")) and "*" in _list(r.get("resources")):
                yield "iam-wildcard"
    for spec in _walk(body):
        containers = _dicts(spec.get("containers")) + _dicts(spec.get("initContainers"))
        if not containers:
            continue
        pod = spec.get("securityContext") or {}
        for c in containers:
            ctx = {**pod, **(c.get("securityContext") or {})}
            if ctx.get("privileged") or spec.get("hostNetwork") or ctx.get("runAsNonRoot") is not True:
                yield "privileged-pod"
            if "@sha256:" not in str(c.get("image", "")):
                yield "mutable-image"


def _workflow(u):
    body = u["body"]
    trigger = json.dumps(body.get("on", body.get(True)))
    jobs = [j for j in (body.get("jobs") or {}).values() if isinstance(j, dict)] if isinstance(body.get("jobs"), dict) else []
    if any(p == "write-all" for p in [body.get("permissions"), *[j.get("permissions") for j in jobs]]):
        yield "ci-write-all"
    for job in jobs:
        for step in _dicts(job.get("steps")):
            uses = str(step.get("uses", ""))
            if uses and not uses.startswith(("./", "docker://")) and not re.search(r"@[0-9a-f]{40}$", uses):
                yield "unpinned-action"
            if "pull_request_target" in trigger and "pull_request.head" in json.dumps(step.get("with"), default=str):
                yield "ci-untrusted-code"


def unit_findings(u, text):
    if u["type"] == "workflow":
        found = _workflow(u)
    elif "/" in u["id"] and u["id"].split("/")[0] == u["type"]:
        found = _kubernetes(u)
    else:
        found = _terraform(u)
    ids = list(dict.fromkeys(found))
    if redact.secrets_in(text[u["start"]:u["end"]]):
        ids.append("secret-literal")
    return ids


def finding(rule, resource, source="code"):
    severity, category, path, why = RULES[rule]
    return {"id": f"{rule}@{resource}", "rule": rule, "resource": resource, "severity": severity,
            "category": category, "paved_path": path, "why": why, "source": source}


def scan(text: str, live: str = "") -> dict:
    parsed = units.parse(text)
    found = [finding(r, u["id"]) for u in parsed for r in unit_findings(u, text)]
    drift = []
    if live.strip():
        declared = {u["id"]: u for u in parsed}
        for u in units.parse(live):
            have = declared.get(u["id"])
            if have is None:
                drift.append({"resource": u["id"], "kind": "created outside code"})
            elif have["body"] != u["body"]:
                drift.append({"resource": u["id"], "kind": "changed outside code"})
            else:
                continue
            known = {f["id"] for f in found}
            found += [f for r in unit_findings(u, live) if (f := finding(r, u["id"], "live only"))["id"] not in known]
    order = list(WEIGHT)
    found = list({f["id"]: f for f in found}.values())
    found.sort(key=lambda f: order.index(f["severity"]))
    return {"findings": found, "drift": drift, "resources": [u["id"] for u in parsed],
            "risk": sum(WEIGHT[f["severity"]] for f in found)}
