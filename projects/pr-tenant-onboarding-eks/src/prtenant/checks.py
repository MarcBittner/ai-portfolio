"""The merge gate: policy checks on the tenant file, then probes between this tenant and its neighbours.

Code decides every verdict. Each denial probe has a positive control, so a tenant that cannot work also fails.
"""

from __future__ import annotations

from fnmatch import fnmatch

from .spec import EXISTING, GOOD_IMAGE, REGISTRY, defaults

# Synthetic scan results standing in for a Syft inventory matched by Grype.
SCANS = {
    GOOD_IMAGE: [("Medium", "zlib 1.3.0: example finding, fix available")],
    f"{REGISTRY}/identity-edge:2.6.0": [("Critical", "openssl 3.0.1: example remote code execution, fixed in 2.8.1"),
                                        ("High", "libxml2 2.9: example memory corruption")],
}
PROTECTED = ("kube-system", "argocd", "istio-system", "default")
ALLOWED_ACTIONS = ("s3:GetObject", "s3:PutObject", "s3:ListBucket", "sqs:SendMessage", "sqs:ReceiveMessage", "kms:Decrypt")


def _check(cid: str, tool: str, title: str, ok: bool, detail: str, fix: str) -> dict:
    return {"id": cid, "tool": tool, "title": title, "ok": ok, "detail": detail, "fix": "" if ok else fix}


def policies(t: dict) -> list[dict]:
    n, image = t["name"], t["image"]
    taken = n in EXISTING or n in PROTECTED
    own_registry = image.startswith(REGISTRY + "/")
    pinned = not image.endswith(":latest")
    scan = SCANS.get(image)
    bad = [text for severity, text in scan or [] if severity in ("Critical", "High")]
    extra = [a for a in t["iam_actions"] if a not in ALLOWED_ACTIONS]
    outside = [s for s in t["allow_from"] if s not in (n, "istio-ingress")]
    return [
        _check("name", "pipeline", "Tenant name is new and not reserved", not taken,
               f"{n} is {'already used' if taken else 'free'}", "Pick a name no tenant or system namespace uses."),
        _check("quota", "Kyverno", "Quota fits the self-service limit", t["cpu"] <= 32 and t["memory_gib"] <= 128,
               f"{t['cpu']} CPU / {t['memory_gib']} GiB; limit 32 / 128", "Set cpu to 32 or less and memory_gib to 128 or less."),
        _check("image", "Kyverno", "Image is from our registry with a fixed tag", own_registry and pinned,
               image, f"Use {GOOD_IMAGE}."),
        _check("scan", "Syft + Grype", "No critical or high vulnerabilities", scan is not None and not bad,
               "; ".join(bad) or ("no scan on record for this image" if scan is None else "no critical or high findings"),
               f"Use {GOOD_IMAGE}."),
        _check("mtls", "Istio", "Mutual TLS is strict", t["mtls"] == "STRICT", f"PeerAuthentication mode {t['mtls']}",
               "Set mtls to STRICT."),
        _check("network", "NetworkPolicy", "Only this tenant and the ingress gateway can call in", not outside,
               "also open to " + ", ".join(outside) if outside else "own namespace and istio-ingress",
               f"Set allow_from to [{n}, istio-ingress]."),
        _check("iam", "IRSA", "AWS role is limited to listed actions", not extra,
               "not allowed: " + ", ".join(extra) if extra else ", ".join(t["iam_actions"]) or "no AWS actions",
               "Set iam_actions to [s3:GetObject, s3:PutObject]."),
        _check("secrets", "external-secrets", "Secrets stay under the tenant's own path", t["secrets_path"] == f"tenants/{n}/",
               t["secrets_path"], f"Set secrets_path to tenants/{n}/."),
    ]


def _calls(source: str, target: dict) -> bool:
    return source in target["allow_from"] or "*" in target["allow_from"]


def _reads_secret(reader: dict, owner: str) -> bool:
    path = reader["secrets_path"]
    return fnmatch(f"tenants/{owner}/", path + "*")


def probes(t: dict) -> list[dict]:
    n = t["name"]
    results = []

    def add(title: str, expected: bool, actual: bool) -> None:
        results.append({"title": title, "expect": "allowed" if expected else "denied",
                        "got": "allowed" if actual else "denied", "ok": expected == actual})

    for other in (o for o in EXISTING if o != n):
        add(f"{other} calls {n}", False, _calls(other, t))
        add(f"{n} calls {other}", False, _calls(n, defaults(other)))
        add(f"{n} reads secrets of {other}", False, _reads_secret(t, other))
    add(f"{n} calls itself (control)", True, _calls(n, t))
    add(f"ingress gateway reaches {n} (control)", True, _calls("istio-ingress", t))
    add(f"{n} reads its own secrets (control)", True, _reads_secret(t, n))
    return results


def evaluate(t: dict) -> dict:
    policy, probe = policies(t), probes(t)
    blocked = [c["id"] for c in policy if not c["ok"]] + [p["title"] for p in probe if not p["ok"]]
    return {"policies": policy, "probes": probe, "mergeable": not blocked, "blocked_by": blocked}


def repair(t: dict) -> dict:
    """The safe value for each failing field. A taken name is left for a person to choose."""
    failed = {c["id"] for c in policies(t) if not c["ok"]}
    safe = defaults(t["name"])
    out = dict(t)
    if "quota" in failed:
        out["cpu"], out["memory_gib"] = min(t["cpu"], 32), min(t["memory_gib"], 128)
    for check, field in (("image", "image"), ("scan", "image"), ("mtls", "mtls"), ("iam", "iam_actions"),
                         ("secrets", "secrets_path")):
        if check in failed:
            out[field] = safe[field]
    if "network" in failed or any(not p["ok"] for p in probes(t)):
        out["allow_from"] = safe["allow_from"]
    return out
