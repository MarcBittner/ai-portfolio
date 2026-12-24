"""An invented Configuration Manager site, held in SQLite tables shaped like (much smaller) site database views."""

import ipaddress
import sqlite3

SITE_CODE = "P01"
UPDATE_PKG = ("P0100123", "December cumulative update")
OSD_PKGS = [("P01000A1", "Windows 11 operating system image"), ("P01000D7", "Lab PC driver package")]

# name, distribution point, software update point, subnet prefix
SITES = {
    "LMC": ("Lakeshore Medical Center", "DP-LMC01", "SUP01", "10.10"),
    "NVH": ("North Valley Hospital", "DP-NVH01", "SUP01", "10.20"),
    "WFC": ("Westfield Clinics", "DP-WFC01", "SUP02", "10.30"),
    "CIC": ("Cedar Imaging Center", "DP-WFC01", "SUP01", "10.44"),
}
# device type code, label, ring
KINDS = {
    "IT": ("IT pilot PC", 0),
    "REG": ("registration desk", 1),
    "NS": ("nurse station", 2),
    "IMG": ("imaging workstation", 3),
    "LAB": ("lab PC", 3),
}
FLEET = {
    "LMC": {"IT": 12, "REG": 40, "NS": 90, "IMG": 8, "LAB": 14},
    "NVH": {"IT": 4, "REG": 18, "NS": 46, "IMG": 5, "LAB": 9},
    "WFC": {"IT": 4, "REG": 22, "NS": 20, "IMG": 3, "LAB": 4},
    "CIC": {"REG": 4, "IMG": 10},
}
# Ring 3 devices patch only inside a maintenance window, measured in minutes.
UPDATE_MAX_RUNTIME = 60
WINDOWS = {"imaging workstation": 30, "lab PC": 120}

SCHEMA = """
CREATE TABLE v_R_System(ResourceID INTEGER PRIMARY KEY, Name0 TEXT, Site TEXT, Kind TEXT, Ring INTEGER, IPAddress TEXT, Subnet TEXT, Deployment TEXT);
CREATE TABLE v_CH_ClientSummary(ResourceID INTEGER, ClientActive INTEGER, WmiHealthy INTEGER, LastPolicyRequestHours INTEGER);
CREATE TABLE vSMS_Boundary(BoundaryID INTEGER PRIMARY KEY, Value TEXT, DisplayName TEXT, BoundaryGroup TEXT);
CREATE TABLE vSMS_BoundaryGroupSiteSystems(BoundaryGroup TEXT, ServerName TEXT, Role TEXT);
CREATE TABLE v_DistributionPointStatus(PackageID TEXT, PackageName TEXT, ServerName TEXT, State TEXT, FreeGB REAL);
CREATE TABLE v_SiteSystemStatus(ServerName TEXT, Component TEXT, Status TEXT);
CREATE TABLE v_ServiceWindow(Kind TEXT, Minutes INTEGER);
CREATE TABLE v_UpdateComplianceStatus(ResourceID INTEGER, Status TEXT);
"""

# Faults planted in the site. Each is cleared by one remediation.
WMI_BROKEN = {"LMC-NS-0007", "LMC-NS-0031", "LMC-REG-0012", "LMC-NS-0064"}
OSD_DEVICE = "NVH-LAB-0003"
STILL_PENDING = {"LMC-NS-0050", "WFC-REG-0009"}


def fleet_rows() -> list[tuple]:
    rows, rid = [], 0
    for site, kinds in FLEET.items():
        n = 0
        for code, count in kinds.items():
            label, ring = KINDS[code]
            for i in range(1, count + 1):
                rid += 1
                n += 1
                name = f"{site}-{code}-{i:04d}"
                prefix = SITES[site][3]
                ip = f"{prefix}.{0 if site == 'CIC' else 1 + n // 200}.{10 + n % 200}"
                subnet = str(ipaddress.ip_network(f"{ip}/24", strict=False))
                deployment = "osd" if name == OSD_DEVICE else "update"
                rows.append((rid, name, site, label, ring, ip, subnet, deployment))
    return rows


def build(fixed: frozenset[str] = frozenset()) -> sqlite3.Connection:
    """Return the site as it stands after the named faults have been remediated."""
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    rows = fleet_rows()
    db.executemany("INSERT INTO v_R_System VALUES (?,?,?,?,?,?,?,?)", rows)

    subnets = sorted({r[6] for r in rows}, key=lambda s: ipaddress.ip_network(s))
    for i, s in enumerate(subnets, 1):
        site = next(k for k, v in SITES.items() if s.startswith(v[3] + "."))
        if site == "CIC" and "boundary" not in fixed:
            continue
        group = "BG-WFC" if site == "CIC" else f"BG-{site}"
        db.execute("INSERT INTO vSMS_Boundary VALUES (?,?,?,?)", (i, s, f"{SITES[site][0]} {s}", group))
    for site, (_, dp, sup, _) in SITES.items():
        if site == "CIC":
            continue
        db.executemany(
            "INSERT INTO vSMS_BoundaryGroupSiteSystems VALUES (?,?,?)",
            [(f"BG-{site}", dp, "distribution point"), (f"BG-{site}", sup, "software update point"),
             (f"BG-{site}", "MP01", "management point")],
        )

    for dp in ("DP-LMC01", "DP-NVH01", "DP-WFC01"):
        for pkg, name in [UPDATE_PKG, *OSD_PKGS]:
            state, free = "Success", 212.0
            if dp == "DP-NVH01":
                free = 212.0 if "content" in fixed else 1.4
                if pkg == UPDATE_PKG[0] and "content" not in fixed:
                    state = "Failed"
                if pkg == OSD_PKGS[1][0] and "osd" not in fixed:
                    state = "Not targeted"
            db.execute("INSERT INTO v_DistributionPointStatus VALUES (?,?,?,?,?)", (pkg, name, dp, state, free))

    db.executemany(
        "INSERT INTO v_SiteSystemStatus VALUES (?,?,?)",
        [("MP01", "management point", "OK"), ("SUP01", "WSUS application pool", "OK"),
         ("SUP02", "WSUS application pool", "OK" if "wsus" in fixed else "Stopped")],
    )
    for kind, minutes in WINDOWS.items():
        if kind == "imaging workstation" and "window" in fixed:
            minutes = 120
        db.execute("INSERT INTO v_ServiceWindow VALUES (?,?)", (kind, minutes))

    for rid, name, *_ in rows:
        broken = name in WMI_BROKEN and "wmi" not in fixed
        db.execute("INSERT INTO v_CH_ClientSummary VALUES (?,?,?,?)",
                   (rid, 0 if broken else 1, 0 if broken else 1, 310 if broken else 1 + rid % 7))
    return db


def set_compliance(db: sqlite3.Connection, blocked: set[str]) -> None:
    for r in db.execute("SELECT ResourceID, Name0 FROM v_R_System").fetchall():
        status = "Failed" if r["Name0"] in blocked else ("Pending restart" if r["Name0"] in STILL_PENDING else "Installed")
        db.execute("INSERT INTO v_UpdateComplianceStatus VALUES (?,?)", (r["ResourceID"], status))
