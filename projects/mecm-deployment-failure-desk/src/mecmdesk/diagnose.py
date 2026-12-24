"""Walks one PC through the delivery chain in the order an engineer checks it, and stops at the first broken link."""

import ipaddress
import sqlite3
from pathlib import Path

from mecmdesk import sitedata as sd

REMEDIATIONS = Path(__file__).parent / "remediations"

CAUSES = {
    "wmi": {
        "title": "WMI repository on the client is damaged, so the agent has stopped reporting",
        "code": "0x80041010", "script": "repair-client-wmi.ps1",
        "risk": "Restarts the WMI and SMS Agent Host services on the listed PCs. Run outside patient-facing hours.",
        "rollback": "Salvage keeps the existing repository. If it fails, reinstall the client with ccmsetup.",
    },
    "boundary": {
        "title": "Subnet is in no boundary, so clients are offered no distribution point",
        "code": "0x87D00607", "script": "add-subnet-boundary.ps1",
        "risk": "Changes which distribution point the whole subnet uses. No service restart.",
        "rollback": "Remove the boundary from the group, then delete it.",
    },
    "content": {
        "title": "Update package failed to copy to the distribution point because its content drive is full",
        "code": "0x87D00607", "script": "redistribute-content.ps1",
        "risk": "Frees space first, then sends the package again over the site link.",
        "rollback": "No client change until the package shows Success.",
    },
    "osd": {
        "title": "A driver package used by the task sequence was never sent to this distribution point",
        "code": "0x80040102", "script": "distribute-osd-content.ps1",
        "risk": "Adds content to one distribution point. The PC must be booted into the task sequence again.",
        "rollback": "Remove the content from the distribution point.",
    },
    "wsus": {
        "title": "WSUS application pool on the software update point is stopped, so scans fail",
        "code": "0x80244022", "script": "restart-wsus-pool.ps1",
        "risk": "Restarts the update catalog for every client of this software update point.",
        "rollback": "Restore the previous application pool memory limit.",
    },
    "window": {
        "title": "Maintenance window is shorter than the update's maximum run time, so it never starts",
        "code": "0x87D00667", "script": "widen-maintenance-window.ps1",
        "risk": "Imaging workstations are clinical devices. Needs an approved change and the imaging lead's agreement.",
        "rollback": "Set the window back to 30 minutes.",
    },
}

STEPS = [
    ("client", "Client agent health"),
    ("boundary", "Boundary and boundary group"),
    ("policy", "Management point policy"),
    ("content", "Content on the distribution point"),
    ("scan", "Software update point scan"),
    ("window", "Maintenance window"),
]


def _rows(db: sqlite3.Connection, sql: str, *args) -> list[dict]:
    return [dict(r) for r in db.execute(sql, args).fetchall()]


def boundary_group(db: sqlite3.Connection, ip: str) -> str:
    addr = ipaddress.ip_address(ip)
    for b in db.execute("SELECT Value, BoundaryGroup FROM vSMS_Boundary"):
        if addr in ipaddress.ip_network(b["Value"]):
            return b["BoundaryGroup"]
    return ""


def device(db: sqlite3.Connection, name: str) -> dict | None:
    got = _rows(db, "SELECT * FROM v_R_System WHERE Name0 = ?", name)
    return got[0] if got else None


def _check(db: sqlite3.Connection, d: dict, step: str, group: str) -> tuple[str, str, str, list[dict]]:
    """Returns (fault key or '', what was found, the query, its rows)."""
    site_dp = sd.SITES[d["Site"]][1]
    if step == "client":
        q = "SELECT ClientActive, WmiHealthy, LastPolicyRequestHours FROM v_CH_ClientSummary WHERE ResourceID = ?"
        r = _rows(db, q, d["ResourceID"])
        ok = r[0]["WmiHealthy"] and r[0]["ClientActive"]
        return ("" if ok else "wmi"), ("Active, WMI healthy" if ok else
                                        f"Inactive: no policy request for {r[0]['LastPolicyRequestHours']} hours, WMI check failed"), q, r
    if step == "boundary":
        q = "SELECT BoundaryGroup, Value FROM vSMS_Boundary WHERE Value = ?"
        r = _rows(db, q, d["Subnet"])
        return ("" if group else "boundary"), (f"{d['Subnet']} is in {group}" if group else f"{d['Subnet']} matches no boundary"), q, r
    if step == "policy":
        q = "SELECT ServerName, Component, Status FROM v_SiteSystemStatus WHERE Component = ?"
        r = _rows(db, q, "management point")
        return "", f"{r[0]['ServerName']} status: {r[0]['Status']}", q, r
    if step == "content":
        pkgs = [p for p, _ in (sd.OSD_PKGS if d["Deployment"] == "osd" else [sd.UPDATE_PKG])]
        q = ("SELECT PackageID, PackageName, ServerName, State, FreeGB FROM v_DistributionPointStatus "
             f"WHERE ServerName = ? AND PackageID IN ({','.join('?' * len(pkgs))})")
        r = _rows(db, q, site_dp, *pkgs)
        bad = [x for x in r if x["State"] != "Success"]
        if not bad:
            return "", f"{len(r)} package(s) present on {site_dp}", q, r
        fault = "osd" if d["Deployment"] == "osd" else "content"
        return fault, f"{bad[0]['PackageID']} on {site_dp}: {bad[0]['State']}", q, r
    if step == "scan":
        sup = sd.SITES[d["Site"]][2]
        q = "SELECT ServerName, Component, Status FROM v_SiteSystemStatus WHERE ServerName = ?"
        r = _rows(db, q, sup)
        ok = r[0]["Status"] == "OK"
        return ("" if ok else "wsus"), f"{sup} {r[0]['Component']}: {r[0]['Status']}", q, r
    q = "SELECT Kind, Minutes FROM v_ServiceWindow WHERE Kind = ?"
    r = _rows(db, q, d["Kind"])
    if not r:
        return "", "No maintenance window: installs at the deadline", q, r
    ok = r[0]["Minutes"] >= sd.UPDATE_MAX_RUNTIME or d["Deployment"] == "osd"
    return ("" if ok else "window"), f"Window {r[0]['Minutes']} min, update needs {sd.UPDATE_MAX_RUNTIME} min", q, r


def fault_of(db: sqlite3.Connection, d: dict) -> str:
    group = boundary_group(db, d["IPAddress"])
    for key, _ in STEPS:
        fault = _check(db, d, key, group)[0]
        if fault:
            return fault
    return ""


def logs(d: dict, fault: str) -> list[dict]:
    name, sup = d["Name0"], sd.SITES[d["Site"]][2]
    if not fault and d["Deployment"] == "osd":
        return [{"file": "smsts.log", "line": f"{name}: Task sequence dependencies resolved"}]
    lines = {
        "wmi": ("CcmEval.log", ["Verifying WMI repository consistency ... FAILED",
                                "Connect to root\\ccm failed, error 0x80041010",
                                "Client health evaluation result: unhealthy"]),
        "boundary": ("LocationServices.log", [f"Client IP {d['IPAddress']} subnet {d['Subnet']}",
                                              f"Requesting content location for {sd.UPDATE_PKG[0]}",
                                              "Reply contains 0 distribution points (0x87D00607)"]),
        "content": ("CAS.log", [f"Requesting content {sd.UPDATE_PKG[0]} version 3",
                                "Location reply: no distribution point holds this content",
                                "Download failed: content not found (0x87D00607)"]),
        "osd": ("smsts.log", ["Resolving task sequence references before apply",
                              f"No locations returned for package {sd.OSD_PKGS[1][0]}",
                              "Failed to resolve selected task sequence dependencies (0x80040102)"]),
        "wsus": ("WUAHandler.log", [f"Enabling WUA managed server policy to use {sup}",
                                    "OnSearchComplete: failed to end search job, error 0x80244022",
                                    "Scan failed with error 0x80244022"]),
        "window": ("UpdatesDeployment.log", [f"Deadline passed for {sd.UPDATE_PKG[1]}",
                                             f"Maximum run time {sd.UPDATE_MAX_RUNTIME} min exceeds next service window",
                                             "Install deferred, no service window large enough (0x87D00667)"]),
        "": ("UpdatesDeployment.log", [f"{sd.UPDATE_PKG[1]} evaluation complete", "No action required"]),
    }
    file, text = lines[fault]
    return [{"file": file, "line": f"{name}: {t}"} for t in text]


def affected(db: sqlite3.Connection, fault: str) -> list[str]:
    return [d["Name0"] for d in _rows(db, "SELECT * FROM v_R_System ORDER BY ResourceID") if fault_of(db, d) == fault]


def script_for(fault: str, devices: list[str], db: sqlite3.Connection) -> str:
    text = (REMEDIATIONS / CAUSES[fault]["script"]).read_text()
    subnet = db.execute("SELECT Subnet FROM v_R_System WHERE Site = 'CIC' LIMIT 1").fetchone()["Subnet"]
    values = {
        "@DEVICES@": ",".join(f"'{n}'" for n in devices),
        "@SUBNET@": subnet, "@GROUP@": "BG-WFC", "@SITE@": sd.SITE_CODE,
        "@PACKAGE@": sd.UPDATE_PKG[0] if fault == "content" else sd.OSD_PKGS[1][0],
        "@DP@": "DP-NVH01", "@SUP@": "SUP02",
        "@MINUTES@": "120", "@COLLECTION@": "Clinical - Imaging Workstations",
    }
    for k, v in values.items():
        text = text.replace(k, v)
    return text


def diagnose(db: sqlite3.Connection, name: str) -> dict | None:
    d = device(db, name)
    if d is None:
        return None
    group = boundary_group(db, d["IPAddress"])
    steps, fault = [], ""
    for key, label in STEPS:
        if fault:
            steps.append({"id": key, "label": label, "state": "not reached", "found": "", "query": "", "rows": []})
            continue
        fault, found, q, rows = _check(db, d, key, group)
        steps.append({"id": key, "label": label, "state": "broken" if fault else "ok", "found": found, "query": q, "rows": rows})
    out = {"device": d, "group": group, "steps": steps, "fault": fault, "logs": logs(d, fault), "cause": None}
    if fault:
        hit = affected(db, fault)
        out["cause"] = {**CAUSES[fault], "id": fault, "affected": hit, "script_text": script_for(fault, hit, db)}
    return out
