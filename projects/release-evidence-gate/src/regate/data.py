"""Invented releases of an invented utility team."""

CHECKS = {
    "sast": "Code scan (SAST)",
    "sca": "Dependency scan (SCA)",
    "secrets": "Secret scan",
    "iac": "Infrastructure code scan",
    "dast": "Running-app scan (DAST)",
    "sbom": "Parts list (SBOM)",
    "signature": "Signed artifact",
}


def _f(fid, check, severity, title, where, fix, granted=None):
    return {"id": fid, "check": check, "severity": severity, "title": title, "where": where, "fix": fix, "old_exception": granted}


RELEASES = {
    "work-orders": {
        "name": "Work order API 2.4",
        "about": "Container on Azure Kubernetes",
        "kind": "container",
        "author": "R. Ortiz",
        "ran": ["sast", "sca", "secrets", "sbom", "signature", "dast"],
        "findings": [
            _f("SEC-1", "secrets", "critical", "Database password committed in a settings file", "deploy/settings.prod.json", "Rotate the password, then read it from Key Vault"),
            _f("SCA-1", "sca", "critical", "JSON library allows remote code execution", "requirements.txt", "Upgrade to the patched version"),
            _f("SAST-1", "sast", "high", "Work order search builds SQL from user text", "api/search.py:41", "Use a parameterised query"),
            _f("DAST-1", "dast", "medium", "Session cookie has no Secure flag", "/login", "Set Secure and HttpOnly"),
        ],
    },
    "outage-map": {
        "name": "Outage map 1.9",
        "about": "Web app on Azure App Service",
        "kind": "web",
        "author": "S. Lindqvist",
        "ran": ["sast", "sca", "secrets", "sbom"],
        "findings": [
            _f("SCA-2", "sca", "high", "Map tile library can be made to hang (no patch yet)", "package-lock.json", "Watch for the patch; limit request size",
               {"approver": "D. Hale", "reason": "Behind the firewall until the patch ships", "days": 30, "age": 45}),
            _f("SAST-2", "sast", "medium", "Error page prints the stack trace", "web/errors.js:12", "Show a short message and log the detail"),
        ],
    },
    "network-baseline": {
        "name": "Network baseline 0.7",
        "about": "Terraform for hybrid Azure networking",
        "kind": "infra",
        "author": "M. Achebe",
        "ran": ["iac", "secrets", "sast", "sca", "sbom", "signature"],
        "findings": [
            _f("IAC-1", "iac", "high", "Remote desktop open to the whole internet", "nsg.tf:18", "Restrict the source to the jump-host subnet"),
            _f("IAC-2", "iac", "low", "Storage account has no owner tag", "storage.tf:3", "Add the tag"),
        ],
    },
}
