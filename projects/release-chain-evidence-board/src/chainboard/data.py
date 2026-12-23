"""Invented repositories, dependencies and advisories."""

ADVISORIES = {
    "DEMO-2026-0101": {"package": "libarchive-bind", "severity": "critical", "fixed_in": "3.7.6",
                       "summary": "Crafted archive writes outside the restore folder"},
    "DEMO-2026-0144": {"package": "http-client", "severity": "high", "fixed_in": "2.33.0",
                       "summary": "Credentials forwarded on cross-host redirect"},
    "DEMO-2026-0188": {"package": "yaml-loader", "severity": "high", "fixed_in": "6.0.3",
                       "summary": "Unsafe tag handling runs code on load"},
    "DEMO-2026-0207": {"package": "log-format", "severity": "medium", "fixed_in": "1.9.2",
                       "summary": "Log injection through unescaped newlines"},
}

COMMON = [("tls-core", "3.3.2"), ("grpc-runtime", "1.66.1"), ("metrics-sdk", "0.21.0")]


def _repo(name, platform, team, deps, **gaps):
    settings = {
        "branch_protection": True,
        "signed_commits": True,
        "short_lived_token": True,
        "sbom": True,
        "signing": True,
        "provenance": True,
        "hardened_workload": True,
    }
    settings.update({k: False for k in gaps.get("missing", [])})
    return {"name": name, "platform": platform, "team": team, "deps": COMMON + deps, "settings": settings}


REPOS = [
    _repo("restore-orchestrator", "GitHub", "Recovery",
          [("libarchive-bind", "3.7.1"), ("log-format", "1.9.0")],
          missing=["short_lived_token", "signing", "provenance"]),
    _repo("backup-agent", "GitHub", "Protection", [("http-client", "2.33.0")]),
    _repo("catalog-indexer", "GitLab", "Search", [("yaml-loader", "6.0.1")],
          missing=["signed_commits", "sbom"]),
    _repo("policy-api", "GitHub", "Control plane", [("yaml-loader", "6.0.3")]),
    _repo("tenant-gateway", "GitLab", "Control plane", [("http-client", "2.31.0")],
          missing=["hardened_workload"]),
    _repo("report-worker", "GitLab", "Insights", [("log-format", "1.9.0")],
          missing=["branch_protection", "signed_commits", "short_lived_token", "sbom", "signing",
                   "provenance", "hardened_workload"]),
    _repo("key-rotation-job", "GitHub", "Security", [("log-format", "1.9.2")]),
    _repo("dedupe-engine", "GitHub", "Storage", [("libarchive-bind", "3.7.6")],
          missing=["branch_protection", "provenance"]),
]
