"""Diagnosis from the only thing a disconnected site can give us: a file a person reviewed and sent.

The collector runs on site, redacts, and writes a local file. Nothing is transmitted by the tool.
"""

from __future__ import annotations

import re

MAX_BYTES = 40_000

REDACTIONS = [
    ("bearer token", re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{12,}")),
    ("password", re.compile(r"(?i)(password|passwd|client_secret)\s*[=:]\s*\S+")),
    ("IP address", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("email address", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
]

SIGNATURES = [
    ("IMAGE_PULL", re.compile(r"ImagePullBackOff|ErrImagePull"), "An image is not in the site registry", "Mirror the missing image from the bundle into the site registry."),
    ("SCC_DENIED", re.compile(r"unable to validate against any security context constraint"), "OpenShift refused the pod's user id", "Remove the fixed runAsUser from the chart."),
    ("CERT_TRUST", re.compile(r"x509: certificate signed by unknown authority"), "A service does not trust the site's certificate authority", "Add the site CA bundle to the chart values and restart."),
    ("OIDC_CLAIM", re.compile(r"(?i)missing required claim|claim .* not found in token"), "The identity provider sends a different claim name", "Map the provider's group claim in values."),
    ("MIGRATION", re.compile(r"(?i)migration .* (failed|dirty)"), "The database migration stopped part way", "Restore the pre-upgrade backup, then upgrade through the intermediate release."),
    ("DISK", re.compile(r"(?i)no space left on device|DiskPressure"), "A node ran out of disk", "Free space or grow the volume that holds container images."),
]

SAMPLE_LOG = """# collected on site, no network used
cluster: openshift 4.16 (kubernetes 1.29)
release: 2.5
event: Warning FailedCreate replicaset/policy-decision: pods is forbidden: unable to validate against any security context constraint: runAsUser: Invalid value: 1000
event: Warning Failed pod/db-migrator-7d9: Failed to pull image "registry.site.local/platform/db-migrator:2.5": ImagePullBackOff
log platform-api: calling https://10.20.4.17/keys with Authorization: Bearer eyJhbGciOiJSUzI1NiJ9.c2FtcGxl.c2ln
log platform-api: db connect password=hunter2-sample failed, retrying
log authz-sidecar: notify admin.user@site.local: waiting for policy-decision
"""


def redact(text: str) -> tuple[str, dict[str, int]]:
    counts: dict[str, int] = {}
    for label, pattern in REDACTIONS:
        text, n = pattern.subn(f"[removed {label}]", text)
        if n:
            counts[label] = n
    return text, counts


def diagnose(text: str) -> dict:
    clean, counts = redact(text)
    lines = clean.splitlines()
    causes = []
    for code, pattern, title, fix in SIGNATURES:
        hit = next(((i, ln) for i, ln in enumerate(lines, 1) if pattern.search(ln)), None)
        if hit:
            causes.append({"code": code, "title": title, "fix": fix, "line": hit[0], "quote": hit[1][:240]})
    return {"redacted": clean, "removed": counts, "causes": causes, "unknown": not causes}
