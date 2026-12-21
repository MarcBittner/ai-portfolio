"""Turns a tool's capability request into a least-privilege Windows sandbox plan.

The plan is data (what to apply with CreateRestrictedToken, AppContainer, a Job object and
Windows Filtering Platform rules). This demo does not execute it.
"""
from __future__ import annotations

SAMPLES = {
    "read_part_file": {"reads": ["C:/Projects/Bracket/*.sldprt"], "writes": [], "network": [], "children": []},
    "export_step": {"reads": ["C:/Projects/Bracket/*"], "writes": ["C:/Projects/Bracket/out"], "network": [], "children": []},
    "web_fetch": {"reads": [], "writes": [], "network": ["docs.vendor.example:443"], "children": []},
    "run_script": {"reads": ["C:/Projects/Bracket/*"], "writes": ["C:/Users/*/AppData/Roaming"], "network": ["*"], "children": ["powershell.exe", "cmd.exe"]},
}

DENY_WRITE_PREFIXES = ("C:/Windows", "C:/Program Files", "C:/Users/*/AppData/Roaming", "HKLM", "HKCU/Software/Microsoft/Windows/CurrentVersion/Run")
SHELLS = {"powershell.exe", "cmd.exe", "wscript.exe", "mshta.exe", "rundll32.exe", "regsvr32.exe"}


def plan(req: dict) -> dict:
    reads, writes = req.get("reads", []), req.get("writes", [])
    net, kids = req.get("network", []), req.get("children", [])
    refused: list[dict] = []
    for w in list(writes):
        if any(w.startswith(p) for p in DENY_WRITE_PREFIXES):
            writes.remove(w)
            refused.append({"asked": f"write {w}", "reason": "persistence or system location; never grantable to an agent tool"})
    for n in list(net):
        if n == "*" or n.startswith("*:") or n.endswith(":*"):
            net.remove(n)
            refused.append({"asked": f"network {n}", "reason": "wildcard egress; name each host:port"})
    for c in list(kids):
        if c.lower() in SHELLS:
            kids.remove(c)
            refused.append({"asked": f"spawn {c}", "reason": "interpreter or LOLBin; run the work in-process or as a signed helper"})
    capabilities = ["internetClient"] if net else []
    return {
        "container": {"kind": "AppContainer", "integrity": "Low", "capabilities": capabilities},
        "token": {"restricted": True, "privileges_removed": ["SeDebugPrivilege", "SeTcbPrivilege", "SeImpersonatePrivilege", "SeBackupPrivilege", "SeRestorePrivilege"], "deny_only_sids": ["BUILTIN\\Administrators"]},
        "job_object": {"kill_on_job_close": True, "active_process_limit": 1 if not kids else 2 + len(kids), "memory_limit_mb": 512, "ui_restrictions": ["DESKTOP", "HANDLES", "READCLIPBOARD", "WRITECLIPBOARD", "SYSTEMPARAMETERS"], "cpu_rate_percent": 25},
        "filesystem_acl": [{"path": p, "access": "read"} for p in reads] + [{"path": p, "access": "read+write"} for p in writes],
        "network_rules": [{"allow": n, "protocol": "tcp"} for n in net] or [{"allow": "none"}],
        "child_processes": kids or "none",
        "granted": {"reads": reads, "writes": writes, "network": net, "children": kids},
        "refused": refused,
        "status": "narrowed" if refused else "granted as asked",
    }
