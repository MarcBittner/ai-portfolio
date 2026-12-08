"""Synthetic advisory index and three fictional customer repositories. Package names are
invented; no real package is accused of anything."""
from __future__ import annotations

AS_OF = "2026-12-08"
SEV = {"none": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


def _p(eco, name, ver, **kw):
    base = {"eco": eco, "name": name, "ver": ver, "install_script": False, "net_at_install": False,
            "typosquat_of": "", "maint_changed_days": 999, "cves": [], "license": "MIT",
            "deprecated": False, "downloads": 1_000_000}
    base.update(kw)
    return f"{eco}:{name}", base


def _cve(cid, sev, fixed, reachable):
    return {"id": cid, "sev": sev, "fixed_in": fixed, "reachable": reachable}


PKGS = dict([
    _p("pypi", "requests", "2.32.3"),
    _p("pypi", "flask", "3.0.3", license="BSD-3-Clause"),
    _p("pypi", "numpy", "2.0.1", license="BSD-3-Clause"),
    _p("pypi", "pydantic", "2.8.2"),
    _p("pypi", "pytest", "8.2.0"),
    _p("pypi", "reqeusts", "2.31.0", typosquat_of="requests", install_script=True,
       net_at_install=True, downloads=41, maint_changed_days=12),
    _p("pypi", "acme-pay-sdk", "4.2.0", maint_changed_days=9, downloads=88_000),
    _p("pypi", "jsonpatch-fast", "1.3.0", cves=[_cve("SYN-2026-0112", "high", "1.3.4", False)]),
    _p("pypi", "pyyaml-ext", "0.9.1", cves=[_cve("SYN-2026-0207", "critical", "0.9.3", True)]),
    _p("pypi", "pdf-render-lite", "2.1.0", license="GPL-3.0"),
    _p("pypi", "oldcrypto", "1.0.4", deprecated=True,
       cves=[_cve("SYN-2026-0090", "medium", "none", False)]),
    _p("pypi", "setup-helper", "0.4.2", install_script=True, net_at_install=True,
       maint_changed_days=3, downloads=310),
    _p("pypi", "lintfmt", "1.1.0", cves=[_cve("SYN-2026-0150", "high", "1.1.2", False)]),
    _p("pypi", "celery-lite", "5.3.1", cves=[_cve("SYN-2026-0140", "medium", "5.3.2", False)]),
    _p("pypi", "kombu-mini", "5.3.0", cves=[_cve("SYN-2026-0141", "high", "5.3.1", False)]),
    _p("npm", "express", "4.19.2"),
    _p("npm", "react", "18.3.1"),
    _p("npm", "left-padder", "1.0.2"),
    _p("npm", "chart-kit", "3.4.0"),
    _p("npm", "lodahs", "4.17.21", typosquat_of="lodash", install_script=True,
       net_at_install=True, downloads=57),
    _p("npm", "event-streamz", "3.3.6", install_script=True, maint_changed_days=5,
       downloads=2_400_000),
    _p("npm", "minimatch-x", "3.0.4", cves=[_cve("SYN-2026-0188", "high", "3.0.6", False)]),
    _p("npm", "color-utils", "1.4.1", install_script=True, maint_changed_days=20),
    _p("npm", "webpack-plug", "5.9.0", cves=[_cve("SYN-2026-0260", "critical", "5.9.2", False)]),
    _p("npm", "httpclient-js", "0.27.1", cves=[_cve("SYN-2026-0301", "critical", "0.27.3", True)]),
    _p("npm", "tinyid", "2.0.0", license="AGPL-3.0"),
    _p("npm", "testrunner", "29.7.0", cves=[_cve("SYN-2026-0270", "medium", "29.7.1", False)]),
])

TRANSITIVE = {
    "pypi:celery-lite": ["kombu-mini"],
    "pypi:acme-pay-sdk": ["oldcrypto"],
    "npm:express": ["minimatch-x"],
    "npm:webpack-plug": ["minimatch-x"],
}

REPOS = {
    "payments-api": {
        "eco": "pypi", "file": "requirements.txt", "distributed": False,
        "manifest": "\n".join([
            "# payments-api", "requests==2.32.3", "flask==3.0.3", "pydantic==2.8.2",
            "acme-pay-sdk==4.2.0", "jsonpatch-fast==1.3.0", "pyyaml-ext==0.9.1",
            "reqeusts==2.31.0", "setup-helper==0.4.2", "pdf-render-lite==2.1.0",
            "celery-lite==5.3.1", "pytest==8.2.0  # dev", "lintfmt==1.1.0  # dev"]),
        "dev": ["pytest", "lintfmt"],
    },
    "web-dashboard": {
        "eco": "npm", "file": "package.json", "distributed": True,
        "manifest": """{
  "name": "web-dashboard",
  "dependencies": {
    "express": "^4.19.2", "react": "^18.3.1", "lodahs": "^4.17.21",
    "left-padder": "~1.0.2", "event-streamz": "3.3.6", "color-utils": "^1.4.1",
    "httpclient-js": "^0.27.1", "tinyid": "^2.0.0", "chart-kit": "^3.4.0"
  },
  "devDependencies": { "webpack-plug": "^5.9.0", "testrunner": "^29.7.0" }
}""",
        "dev": ["webpack-plug", "testrunner"],
    },
    "data-jobs": {
        "eco": "pypi", "file": "requirements.txt", "distributed": False,
        "manifest": "\n".join([
            "numpy==2.0.1", "requests==2.32.3", "pyyaml-ext==0.9.1", "jsonpatch-fast==1.3.0",
            "oldcrypto==1.0.4", "celery-lite==5.3.1", "pytest==8.2.0  # dev",
            "lintfmt==1.1.0  # dev"]),
        "dev": ["pytest", "lintfmt"],
    },
}

ALLOWLIST = [
    {"pkg": "pdf-render-lite", "rule": "copyleft", "repo": "payments-api",
     "by": "legal", "why": "GPL tool used server-side only, never distributed"},
    {"pkg": "color-utils", "rule": "install_script", "repo": "web-dashboard",
     "by": "appsec-lead", "why": "postinstall compiles a vendored native module"},
]

APPROVERS = {"sec-lead": "Customer security lead", "eng-mgr": "Customer engineering manager"}
AUTHORS = {"fde": "Forward-deployed engineer (you)"}

CUSTOMER_REQUESTS = [
    "Anything under a copyleft license in a repo we ship to customers needs a ticket.",
    "Page us if a package that runs an install script was taken over by a new maintainer in the last 30 days.",
    "Warn on any dependency with fewer than 1000 weekly downloads.",
]
