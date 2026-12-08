"""Synthetic fleet, EDR-style alerts, IdP events and change calendar. Seeded. `truth` is the answer key; triage never reads it."""

import random
from dataclasses import dataclass, field

DEPTS = ["eng", "finance", "ops", "exec", "it", "people"]
SENSITIVE = {"browser_cookies", "lsass", "keychain", "ssh_keys", "cloud_creds"}

# scenario: (technique id, name, truth label, vendor severity)
ATTACKS = {
    "infostealer_cookie_theft": ("T1539", "Steal web session cookie", "high"),
    "mfa_fatigue_remote_tool": ("T1219", "Remote access software after MFA fatigue", "medium"),
    "unsigned_persistence": ("T1543", "Create or modify system process", "medium"),
    "credential_dump": ("T1003", "OS credential dumping", "high"),
    "mcp_server_exfil": ("T1059", "Command and scripting interpreter", "medium"),
    "signed_lolbin_dump": ("T1003", "OS credential dumping", "low"),
}
BENIGN = {
    "mdm_remediation_script": ("T1059", "Command and scripting interpreter", "high"),
    "it_remote_support": ("T1219", "Remote access software", "high"),
    "dev_build_output": ("T1204", "User execution of unsigned binary", "medium"),
    "sanctioned_red_team": ("T1003", "OS credential dumping", "high"),
    "password_manager_extension": ("T1539", "Steal web session cookie", "medium"),
    "ai_assistant_git": ("T1059", "Command and scripting interpreter", "medium"),
    "office_updater": ("T1105", "Ingress tool transfer", "low"),
}


@dataclass
class Fleet:
    seed: int
    devices: dict[str, dict] = field(default_factory=dict)
    alerts: list[dict] = field(default_factory=list)
    changes: list[dict] = field(default_factory=list)


def _devices(rng: random.Random) -> dict[str, dict]:
    dev: dict[str, dict] = {}
    weights = [0.3, 0.2, 0.12, 0.08, 0.2, 0.1]
    for i in range(48):
        dept = rng.choices(DEPTS, weights)[0] if i >= 6 else ("eng" if i < 3 else "it")
        apps = []
        if dept == "eng":
            if rng.random() < 0.8 or i < 3:
                apps.append({"name": "go-bin", "signed": False, "loc": "home_bin"})
            if rng.random() < 0.4 or i < 3:
                apps.append({"name": "dev-tool", "signed": False, "loc": "downloads"})
            if rng.random() < 0.5:
                apps.append({"name": "build-cache", "signed": False, "loc": "temp"})
        elif rng.random() < 0.05:
            apps.append({"name": "pdf-tool", "signed": False, "loc": "downloads"})
        dev[f"dev-{i:03d}"] = {
            "id": f"dev-{i:03d}", "owner": f"user-{i:02d}", "dept": dept, "os": "macos" if dept in ("eng", "exec", "it") or rng.random() < 0.4 else "windows",
            "admin_rights": dept in ("it", "eng") and rng.random() < 0.5, "sensor": "7.18" if rng.random() < 0.85 else "7.04",
            "disk_encrypted": rng.random() < 0.9, "apps": apps}
    ids = list(dev)
    canary = [d for d in ids if dev[d]["dept"] == "it"][:4]
    early = [d for d in ids[:3]] + rng.sample([d for d in ids if d not in canary and d not in ids[:3]], 9)
    for d in ids:
        dev[d]["ring"] = "canary" if d in canary else "early" if d in early else "broad"
    for d in rng.sample([d for d in ids if dev[d]["ring"] == "broad"], 2):
        dev[d]["apps"].append({"name": "updater-helper", "signed": False, "loc": "launchagent"})
    return dev


def build(seed: int = 7) -> Fleet:
    rng = random.Random(seed)
    fl = Fleet(seed=seed, devices=_devices(rng))
    by_dept: dict[str, list[str]] = {}
    for d, v in fl.devices.items():
        by_dept.setdefault(v["dept"], []).append(d)
    used: set[str] = set()

    def pick(*depts: str) -> dict:
        pool = [d for dp in depts for d in by_dept.get(dp, []) if d not in used] or list(fl.devices)
        d = rng.choice(pool)
        used.add(d)
        return fl.devices[d]

    def add(kind: str, label: str, dev: dict, ts: int, proc: dict, target: str, idp: list[dict] | None = None, **extra) -> None:
        table = ATTACKS if label == "attack" else BENIGN
        tid, tname, sev = table[kind]
        fl.alerts.append({"id": "", "ts": ts, "device": dev["id"], "owner": dev["owner"], "dept": dev["dept"], "technique": tid,
                          "technique_name": tname, "vendor_severity": sev, "proc": proc, "target": target, "idp": idp or [],
                          "egress_rare": extra.get("egress_rare", False), "persistence": extra.get("persistence", False),
                          "truth": {"kind": kind, "label": label}})

    def idp(kind: str, ts: int, **kw) -> dict:
        return {"kind": kind, "ts": ts, **kw}

    for _ in range(2):
        d, t = pick("finance", "ops", "people", "exec"), rng.randrange(60, 1300)
        add("infostealer_cookie_theft", "attack", d, t,
            {"name": "chrome-update.exe" if d["os"] == "windows" else "ChromeHelperX", "signer": "none", "parent": "browser", "path": "downloads"},
            "browser_cookies", [idp("session_new_geo", t + rng.randrange(3, 14), country=rng.choice(["RO", "VN", "NG"]))])
    d, t = pick("finance", "people", "ops"), rng.randrange(60, 1300)
    add("mfa_fatigue_remote_tool", "attack", d, t, {"name": "RemoteHelp", "signer": "RemoteHelp Inc", "parent": "browser", "path": "downloads"},
        "none", [idp("mfa_denied_burst", t - 12, denied=rng.randrange(5, 9)), idp("session_new_geo", t + 4, country="UA")])
    add("mfa_fatigue_remote_tool", "attack", d, t + 6, {"name": "RemoteHelp", "signer": "RemoteHelp Inc", "parent": "RemoteHelp", "path": "launchagent"},
        "none", persistence=True)
    d, t = pick("ops", "finance"), rng.randrange(60, 1300)
    add("unsigned_persistence", "attack", d, t, {"name": "updater-helper", "signer": "none", "parent": "browser", "path": "launchagent"},
        "none", persistence=True)
    d, t = pick("it", "eng"), rng.randrange(60, 1300)
    add("credential_dump", "attack", d, t, {"name": "procdump-x", "signer": "none", "parent": "shell", "path": "temp"}, "lsass")
    d, t = pick("eng"), rng.randrange(60, 1300)
    add("mcp_server_exfil", "attack", d, t, {"name": "sh", "signer": "System", "parent": "mcp_server", "path": "system"},
        "ssh_keys", egress_rare=True)
    d, t = pick("exec", "finance"), rng.randrange(60, 1300)
    add("signed_lolbin_dump", "attack", d, t, {"name": "comsvcs-minidump", "signer": "System", "parent": "shell", "path": "system"}, "lsass")

    for _ in range(3):
        d, t = pick("ops", "finance", "people", "eng"), rng.randrange(0, 1400)
        add("mdm_remediation_script", "benign", d, t, {"name": "remediate.sh" if d["os"] == "macos" else "remediate.ps1", "signer": "MDM Vendor",
                                                       "parent": "mdm_agent", "path": "system"}, "none")
        fl.changes.append({"device": d["id"], "ts": t - 5, "until": t + 30, "ticket": f"CHG-{rng.randrange(1000, 9999)}", "kind": "mdm_policy"})
    for _ in range(2):
        d, t = pick("it"), rng.randrange(0, 1400)
        add("it_remote_support", "benign", d, t, {"name": "RemoteHelp", "signer": "RemoteHelp Inc", "parent": "it_console", "path": "applications"},
            "none")
        fl.changes.append({"device": d["id"], "ts": t - 20, "until": t + 60, "ticket": f"SUP-{rng.randrange(1000, 9999)}", "kind": "support_session"})
    for _ in range(3):
        d, t = pick("eng"), rng.randrange(0, 1400)
        add("dev_build_output", "benign", d, t, {"name": "main.test", "signer": "none", "parent": "build_tool", "path": "temp"}, "none")
    d, t = pick("it"), rng.randrange(0, 1400)
    add("sanctioned_red_team", "benign", d, t, {"name": "procdump-x", "signer": "none", "parent": "shell", "path": "temp"}, "lsass")
    fl.changes.append({"device": d["id"], "ts": t - 60, "until": t + 120, "ticket": f"RT-{rng.randrange(100, 999)}", "kind": "red_team"})
    for _ in range(2):
        d, t = pick("finance", "ops", "people", "eng"), rng.randrange(0, 1400)
        add("password_manager_extension", "benign", d, t, {"name": "PasswordMgrHelper", "signer": "PasswordMgr Inc", "parent": "browser",
                                                           "path": "applications"}, "browser_cookies")
    for _ in range(3):
        d, t = pick("eng"), rng.randrange(0, 1400)
        add("ai_assistant_git", "benign", d, t, {"name": "git", "signer": "System", "parent": "ai_assistant", "path": "system"}, "none")
    for _ in range(8):
        d, t = pick(*DEPTS), rng.randrange(0, 1400)
        add("office_updater", "benign", d, t, {"name": "OfficeUpdate", "signer": "Office Vendor", "parent": "updater", "path": "applications"}, "none")

    fl.alerts.sort(key=lambda a: a["ts"])
    for i, a in enumerate(fl.alerts):
        a["id"] = f"ALR-{i + 1:03d}"
    return fl


_CACHE: dict[int, Fleet] = {}


def get(seed: int = 7) -> Fleet:
    if seed not in _CACHE:
        _CACHE[seed] = build(seed)
    return _CACHE[seed]
