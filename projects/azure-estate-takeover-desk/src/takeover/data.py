"""Made-up servers and settings. No real system, company or person."""


def _s(name, os, role, depends=(), restore=None, cert=None, patch=30, admin=False, documented=True, rollback=False, azure=False):
    return {"name": name, "os": os, "role": role, "depends": list(depends), "restore_days": restore, "cert_days": cert,
            "patch_days": patch, "admin_open": admin, "documented": documented, "rollback": rollback, "in_azure": azure}


SERVERS = [
    _s("web-iis-01", "Windows Server 2012 R2", "iis", ["app-svc-01", "sql-01"], restore=200, cert=18, patch=140, admin=True),
    _s("app-svc-01", "Windows Server 2016", "windows-service", ["sql-01", "files-01"], patch=75, documented=False),
    _s("sql-01", "Windows Server 2016", "sql", restore=40, patch=45, rollback=True),
    _s("files-01", "Windows Server 2019", "file-share", restore=30, rollback=True),
    _s("api-lnx-01", "CentOS 7", "linux-app", ["sql-01"], cert=90, patch=300, documented=False, azure=True),
    _s("agent-01", "Ubuntu 22.04", "build-agent", restore=20, rollback=True, azure=True),
]

DECLARED = {
    "network security group": {"remote desktop from": "vpn only", "https from": "anywhere"},
    "storage account": {"public blob access": "off", "minimum TLS": "1.2"},
    "key vault": {"purge protection": "on", "access model": "RBAC"},
}

LIVE = {
    "network security group": {"remote desktop from": "anywhere", "https from": "anywhere"},
    "storage account": {"public blob access": "off", "minimum TLS": "1.0"},
    "key vault": {"purge protection": "on", "access model": "RBAC"},
}

OPTIONS = {
    "remote desktop from": ["vpn only", "anywhere"], "https from": ["anywhere", "vpn only"],
    "public blob access": ["off", "on"], "minimum TLS": ["1.2", "1.0"],
    "purge protection": ["on", "off"], "access model": ["RBAC", "access policies"],
}
