"""Hand-labelled expectations: which checks must fail per site, and which causes each log line must produce."""

from __future__ import annotations

from . import checks, diagnose, engine

SITE_KEYS = {
    "agency-openshift": {"IMAGE_MISSING", "SBOM", "EGRESS", "UPGRADE_PATH", "IDP", "SCC", "INGRESS"},
    "same-site-fixed": set(),
    "edge-k3s": {"K8S_VERSION"},
    "tampered": {"SIGNATURE"},
}
LOG_KEYS = [
    ('Failed to pull image "r/x:1": ErrImagePull', {"IMAGE_PULL"}),
    ("pods is forbidden: unable to validate against any security context constraint", {"SCC_DENIED"}),
    ("Get https://idp: x509: certificate signed by unknown authority", {"CERT_TRUST"}),
    ("token rejected: missing required claim 'groups'", {"OIDC_CLAIM"}),
    ("error: migration 0042 failed, schema is dirty", {"MIGRATION"}),
    ("write /var/lib/containers: no space left on device", {"DISK"}),
    ("INFO server started, all probes passing", set()),
]


def run() -> dict:
    sites = []
    for name, want in SITE_KEYS.items():
        got = {f["code"] for f in engine.review_site(name)["findings"]}
        sites.append({"case": name, "expected": sorted(want), "found": sorted(got), "match": got == want})
    logs = []
    for line, want in LOG_KEYS:
        got = {c["code"] for c in diagnose.diagnose(line)["causes"]}
        logs.append({"case": line, "expected": sorted(want), "found": sorted(got), "match": got == want})
    leaked = [s for s in ("eyJhbGci", "hunter2", "10.20.4.17", "admin.user@") if s in diagnose.diagnose(diagnose.SAMPLE_LOG)["redacted"]]
    m = checks.matrix("2.5.1")
    return {"sites": sites, "logs": logs, "secrets_leaked": len(leaked), "matrix_supported": f"{m['supported']}/{m['total']}",
            "passed": all(r["match"] for r in sites + logs) and not leaked}


if __name__ == "__main__":
    out = run()
    print(out)
    raise SystemExit(0 if out["passed"] else 1)
