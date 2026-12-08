"""Synthetic estate for a fictional company that rents Apple-silicon Macs as compute. No real hosts or keys."""

POOLS = {"A": "build pool, one tenant per host", "B": "customer pool, tenants share hosts through VMs"}


def runners() -> dict:
    return {"runners": [
        {"runner": "mac-build-shared-02", "kind": "self-hosted", "os": "macos-arm64", "ephemeral": False,
         "labels": ["self-hosted", "macos", "arm64", "shared"], "repos": ["fleet-agent", "sdk-public", "orchestrator"],
         "public_repo": True, "network": "fleet-mgmt"},
        {"runner": "mac-build-private-01", "kind": "self-hosted", "os": "macos-arm64", "ephemeral": True,
         "labels": ["self-hosted", "macos", "arm64", "private-build"], "repos": ["orchestrator"],
         "public_repo": False, "network": "build-only"},
    ]}


def secrets() -> dict:
    return {"secrets": [
        {"secret": "FLEET_SSH_DEPLOY_KEY", "scope": "organization", "repos": ["*"], "rotated_days_ago": 412,
         "owner": "dev.old", "owner_active": False},
        {"secret": "RELEASE_BUCKET_TOKEN", "scope": "repository", "repos": ["fleet-agent"], "rotated_days_ago": 21,
         "owner": "dev.rae", "owner_active": True},
        {"secret": "NOTARY_API_KEY", "scope": "environment", "repos": ["fleet-agent"], "rotated_days_ago": 34,
         "owner": "dev.sol", "owner_active": True},
        {"secret": "REGISTRY_PULL_TOKEN", "scope": "repository", "repos": ["orchestrator"], "rotated_days_ago": 9,
         "owner": "dev.rae", "owner_active": True},
    ]}


def artifacts() -> dict:
    return {"releases": [
        {"artifact": "fleet-agent-2.9.0.pkg", "signed": False, "provenance": False, "sbom": False,
         "built_on": "mac-build-shared-02"},
        {"artifact": "orchestrator-5.2.1.tar", "signed": True, "provenance": True, "sbom": True,
         "built_on": "mac-build-private-01"},
        {"artifact": "sdk-1.8.0.zip", "signed": True, "provenance": True, "sbom": True,
         "built_on": "mac-build-private-01"},
    ]}


def fleet() -> dict:
    hosts = []
    for i in range(1, 7):
        hosts.append({"host": f"m2-a-{i:02d}", "pool": "A", "tenant": f"t-{i:03d}", "secure_boot": "full",
                      "mdm_enrolled": True, "admin_credential": f"cred-a{i}", "os": "15.2"})
    for i, tenant in enumerate(["t-007", "t-008", "t-009", "t-010", "t-011", "t-012"], 1):
        hosts.append({"host": f"m2-b-{i:02d}", "pool": "B", "tenant": tenant, "secure_boot": "full",
                      "mdm_enrolled": True, "admin_credential": f"cred-b{i}", "os": "15.2"})
    by = {h["host"]: h for h in hosts}
    for name in ("m2-a-03", "m2-b-02", "m2-b-05"):
        by[name]["secure_boot"] = "reduced"
    by["m2-b-05"]["mdm_enrolled"] = False
    by["m2-b-04"]["admin_credential"] = "cred-b3"
    by["m2-b-03"]["admin_credential"] = "cred-b3"
    return {"hosts": hosts}


def agents() -> dict:
    return {"agents": [
        {"agent": "release-bot", "kind": "coding agent", "tools": ["open_pr", "run_ci", "deploy_prod"],
         "human_approval_for_prod": False, "audit_log": False},
        {"agent": "triage-agent", "kind": "coding agent", "tools": ["read_logs", "open_issue"],
         "human_approval_for_prod": True, "audit_log": True},
    ]}


def evidence() -> dict:
    return {
        "access_reviews": [
            {"review": "ci-admins", "last_review_days_ago": 38, "reviewer": "security", "exceptions_closed": True},
            {"review": "fleet-root", "last_review_days_ago": 52, "reviewer": "security", "exceptions_closed": True},
        ],
        "log_sources": [
            {"source": "ci-audit", "central": True, "retention_days": 400},
            {"source": "mdm-events", "central": True, "retention_days": 400},
            {"source": "host-auth", "central": True, "retention_days": 365},
        ],
        "tenant_wipes": [
            {"pool": "A", "wipe_on_release": True, "verified_days_ago": 6},
            {"pool": "B", "wipe_on_release": True, "verified_days_ago": 6},
        ],
    }


def changes() -> dict:
    return {"changes": [
        {"id": "CHG-101", "title": "Enable remote SSH debugging on pool B for the on-call team",
         "proposer": "human:dev.rae", "pool": "B", "tags": ["remote_access", "credential_change"], "rollback": True},
        {"id": "CHG-102", "title": "Roll a macOS point release to 4 canary hosts in pool A",
         "proposer": "human:dev.sol", "pool": "A", "tags": ["os_update"], "rollback": True, "hosts": 4},
        {"id": "CHG-103", "title": "Reduce secure boot on pool B to load a kernel extension",
         "proposer": "agent:release-bot", "pool": "B", "tags": ["secure_boot_downgrade"], "rollback": False},
    ]}
