"""Hardening, secrets, RBAC and tagging checks on rendered manifests. STIG-aligned themes, not a STIG scan."""

import re

SECRET_NAME = re.compile(r"PASSWORD|TOKEN|SECRET|API_?KEY|PRIVATE_KEY", re.IGNORECASE)
STORES = {"il2": "aws-secrets-manager", "il4": "aws-secrets-manager", "il5": "azure-key-vault"}
TAGS = ("impact-level", "program", "task-order", "owner", "cost-center")
WORKLOADS = ("Deployment", "StatefulSet", "DaemonSet")

# id: (title, fix, levels where it blocks; elsewhere it warns)
RULES = {
    "HARD-01": ("Container must not be privileged", "Set securityContext.privileged: false.", "245"),
    "HARD-02": ("Container must run as non-root", "Set securityContext.runAsNonRoot: true.", "245"),
    "HARD-03": ("Privilege escalation must be off", "Set allowPrivilegeEscalation: false.", "245"),
    "HARD-04": ("All Linux capabilities must be dropped", "Set capabilities.drop: [ALL] and add none.", "245"),
    "HARD-05": ("Root filesystem should be read-only", "Set readOnlyRootFilesystem: true.", "45"),
    "HARD-06": ("CPU and memory requests and limits required", "Set resources.requests and resources.limits.", "245"),
    "IMG-01": ("Image must come from this level's registry", "Use the registry set in the level's values file.", "245"),
    "IMG-02": ("Image must be pinned by digest", "Set image.digest to the scanned sha256.", "45"),
    "SEC-01": ("Secret value written in plain text", "Move it to the secret store and reference it under secrets.", "245"),
    "SEC-02": ("Secrets must come from this level's approved store", "Use the level's secretStore.name.", "245"),
    "RBAC-01": ("Role grants a wildcard", "List the exact apiGroups, resources and verbs.", "245"),
    "RBAC-02": ("Pipeline role can read or change secrets", "Remove secrets from the role's resources.", "245"),
    "RBAC-03": ("Service account token is mounted", "Set serviceAccount.automountToken: false.", "45"),
    "NET-01": ("No default-deny network policy", "Set defaultDeny: true.", "45"),
    "HA-01": ("Fewer than two replicas", "Set replicas to 2 or more.", "45"),
    "TAG-01": ("Governance tag missing", "Fill every value under tags.", "245"),
}


def _finding(level: str, rule: str, obj: str, detail: str) -> dict:
    title, fix, blocks = RULES[rule]
    return {"rule": rule, "title": title, "object": obj, "detail": detail, "fix": fix,
            "blocking": level[-1] in blocks}


def evaluate(level: str, docs: list[dict]) -> list[dict]:
    out: list[dict] = []
    for d in docs:
        kind, meta = d.get("kind"), d.get("metadata") or {}
        obj = f"{kind}/{meta.get('name')}"

        def add(rule, detail, obj=obj):
            out.append(_finding(level, rule, obj, detail))

        if kind in WORKLOADS or kind == "ExternalSecret":
            labels = meta.get("labels") or {}
            missing = [t for t in TAGS if not labels.get(t)]
            if missing:
                add("TAG-01", "missing " + ", ".join(missing))
        if kind in WORKLOADS:
            spec = d["spec"]
            pod = spec["template"]["spec"]
            if int(spec.get("replicas") or 0) < 2:
                add("HA-01", f"replicas is {spec.get('replicas')}")
            if pod.get("automountServiceAccountToken") is not False:
                add("RBAC-03", "automountServiceAccountToken is not false")
            for c in pod.get("containers") or []:
                _container(level, c, add)
        elif kind == "ExternalSecret":
            store = (d["spec"].get("secretStoreRef") or {}).get("name")
            if store != STORES[level]:
                add("SEC-02", f"store is {store}, expected {STORES[level]}")
        elif kind in ("Role", "ClusterRole"):
            for r in d.get("rules") or []:
                words = [*(r.get("apiGroups") or []), *(r.get("resources") or []), *(r.get("verbs") or [])]
                if "*" in words:
                    add("RBAC-01", f"verbs {r.get('verbs')} on {r.get('resources')}")
                if {"secrets", "*"} & set(r.get("resources") or []):
                    add("RBAC-02", "resources include secrets")
    if not any(d.get("kind") == "NetworkPolicy" for d in docs):
        out.append(_finding(level, "NET-01", f"Namespace/gis-{level}", "no NetworkPolicy is rendered"))
    return out


def _container(level: str, c: dict, add) -> None:
    sc = c.get("securityContext") or {}
    if sc.get("privileged"):
        add("HARD-01", "privileged: true")
    if sc.get("runAsNonRoot") is not True:
        add("HARD-02", f"runAsNonRoot is {sc.get('runAsNonRoot')}")
    if sc.get("allowPrivilegeEscalation") is not False:
        add("HARD-03", "allowPrivilegeEscalation is not false")
    caps = sc.get("capabilities") or {}
    if "ALL" not in (caps.get("drop") or []) or caps.get("add"):
        add("HARD-04", f"drop {caps.get('drop')}, add {caps.get('add')}")
    if sc.get("readOnlyRootFilesystem") is not True:
        add("HARD-05", "readOnlyRootFilesystem is not true")
    res = c.get("resources") or {}
    if any(not (res.get(k) or {}).get(r) for k in ("requests", "limits") for r in ("cpu", "memory")):
        add("HARD-06", "a request or limit is missing")
    image = str(c.get("image"))
    if not image.startswith(f"registry.{level}.example/"):
        add("IMG-01", image.split("@")[0])
    if not re.search(r"@sha256:[0-9a-f]{64}$", image):
        add("IMG-02", image.split("@")[0] + " has no sha256 digest")
    for e in c.get("env") or []:
        if "value" in e and e["value"] and SECRET_NAME.search(e.get("name", "")):
            add("SEC-01", f"env {e['name']} has a literal value")
