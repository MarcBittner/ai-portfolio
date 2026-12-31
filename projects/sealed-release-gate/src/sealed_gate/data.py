"""Made-up releases, customer and findings. The CVE number and its due date come from the CISA KEV catalogue."""
from __future__ import annotations

import hashlib

VENDOR = "Quillstone Systems (made up)"
CUSTOMER = "Ridgeline Records Office (made up)"
PRODUCT = "quill"
INSTALLED = "2.4.0"
GATE_DAY = "2026-12-31"
NOW = "2026-12-31T14:00:00+00:00"
WINDOW_DAYS = (1, 3)
WINDOW_HOUR = 22
WINDOW_TEXT = "Tuesday and Thursday, 22:00 to 02:00 UTC"
SLO = 99.9
SLO_DAYS = 30

RULE_URL = "https://www.fedramp.gov/2026/providers/rev5/d/vulnerability-detection-and-response/"
NOTICE_URL = "https://www.fedramp.gov/notices/0014/"
KEV_URL = "https://www.cisa.gov/known-exploited-vulnerabilities-catalog"
KEV_VERSION = "2026.12.31"
RULE_PVR = (
    "Providers SHOULD partially mitigate vulnerabilities, fully mitigate vulnerabilities, or remediate vulnerabilities to a lower Potential Agency Impact N-rating within the maximum timeframes from evaluation shown below"
)
RULE_KEV = (
    "Providers SHOULD remediate Known Exploited Vulnerabilities according to the due dates in the CISA Known Exploited Vulnerabilities Catalog (even if the vulnerability has been fully mitigated) as required by CISA Binding "
    "Operational Directive (BOD) 26-04 or any successor guidance from CISA."
)
# VDR-TFR-PVR, Rev5 Class D, in hours: PAIN rating -> (LEV + IRV, LEV + NIRV, NLEV)
TIMEFRAMES = {5: (12, 24, 192), 4: (48, 192, 768), 3: (192, 384, 1536), 2: (576, 2304, 4608)}

# id, package, affected versions, fixed version, PAIN, likely exploitable, internet reachable, evaluated, KEV due date, title
ADVISORIES = [
    ("CVE-2021-44228", "log4j-core", ("2.14.1",), "2.17.1", 4, True, False, "2026-12-29", "2021-12-24", "Apache Log4j2 Remote Code Execution Vulnerability"),
    ("DEMO-2026-0101", "report-renderer", ("1.4.2",), "1.4.3", 3, True, False, "2026-12-22", None, "Made-up finding: a crafted report template can stop the renderer"),
    ("DEMO-2026-0102", "metrics-agent", ("0.9.1",), "0.9.4", 2, False, False, "2026-12-15", None, "Made-up finding: a debug page shows build settings"),
]


def digest(name: str) -> str:
    return "sha256:" + hashlib.sha256(name.encode()).hexdigest()


def _images(version: str, tagged: str | None = None) -> dict[str, dict]:
    out = {}
    for name, replicas in (("gateway", 2), ("api", 3), ("worker", 4)):
        repo = f"registry.sealed.internal/{PRODUCT}/{name}"
        ref = f"{repo}:latest" if name == tagged else f"{repo}@{digest(f'{name}-{version}')}"
        out[name] = {"image": ref, "replicas": replicas, "digest": digest(f"{name}-{version}")}
    return out


def _parts(log4j: str, net: str, glibc: str) -> dict[str, list[tuple[str, str]]]:
    return {
        "gateway": [("golang.org/x/net", net), ("metrics-agent", "0.9.1")],
        "api": [("glibc", glibc), ("fastapi", "0.115.0")],
        "worker": [("log4j-core", log4j), ("report-renderer", "1.4.2")],
    }


def _release(version, label, note, log4j="2.17.1", net="0.17.0", glibc="2.36-9+deb12u3", tagged=None, unhealthy=None):
    return {"version": version, "label": label, "note": note, "images": _images(version, tagged), "parts": _parts(log4j, net, glibc), "unhealthy": unhealthy}


RELEASES = {
    "2.5.0": _release("2.5.0", "2.5.0: the monthly release", "Carries an old logging library with a known exploited flaw.", log4j="2.14.1"),
    "2.5.1": _release("2.5.1", "2.5.1: the repaired release", "The logging library is updated."),
    "2.5.2": _release("2.5.2", "2.5.2: one image by tag", "The gateway image is named by a tag, not by a digest.", tagged="gateway"),
    "2.6.0": _release("2.6.0", "2.6.0: passes the gate, fails in the cluster", "Its worker never answers its health check.", unhealthy="worker"),
}
