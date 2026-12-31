"""Made-up release candidates, packages, advisories, keys and robots."""

CANDIDATES = {
    "robot": {
        "name": "Robot software", "version": "5.2.0", "previous": "5.1.3", "key": "fw-2026",
        "changes": [
            {"path": "robot/safety/lamp_interlock.py", "diff": "@@ -40,4 +40,4 @@\n-    if door.open or motion.detected:\n+    if door.open:\n         lamps.off()"},
            {"path": "robot/nav/costmap.py", "diff": "@@ -12,2 +12,2 @@\n-INFLATION_M = 0.35\n+INFLATION_M = 0.30"},
            {"path": "robot/ui/strings_de.json", "diff": "@@ -3 +3 @@\n-\"Start\": \"Start\"\n+\"Start\": \"Starten\""},
        ],
        "packages": [["mapserve", "3.4.0", "3.4.0"], ["cborlite", "1.9.2", "1.8.0"], ["vision-rt", "0.7.1", "0.7.1"]],
    },
    "fleet": {
        "name": "Fleet service", "version": "2.14.0", "previous": "2.13.2", "key": "svc-2026",
        "changes": [
            {"path": "fleet/api/routes/reports.py", "diff": "@@ -8,3 +8,6 @@\n+@router.get(\"/sites/{site_id}/reports\")\n+def reports(site_id: str):\n+    return db.query(f\"select * from runs where site = '{site_id}'\")"},
            {"path": "fleet/deploy/network.tf", "diff": "@@ -21,2 +21,2 @@\n-  cidr_blocks = [\"10.20.0.0/16\"]\n+  cidr_blocks = [\"0.0.0.0/0\"]"},
            {"path": "fleet/web/theme.css", "diff": "@@ -1 +1 @@\n-:root{--gap:8px}\n+:root{--gap:12px}"},
        ],
        "packages": [["webframe", "4.2.1", "4.2.1"], ["tokenkit", "2.0.0", "2.0.0"], ["queue-client", "5.1.0", "5.0.4"]],
    },
    "agent": {
        "name": "Update agent", "version": "1.8.0", "previous": "1.7.0", "key": "fw-2023",
        "changes": [
            {"path": "agent/ota/install.py", "diff": "@@ -55,3 +55,3 @@\n-    verify_signature(bundle, trusted_keys)\n+    if not config.skip_verify:\n+        verify_signature(bundle, trusted_keys)"},
            {"path": "agent/net/client.py", "diff": "@@ -9,2 +9,2 @@\n-ctx.check_hostname = True\n+ctx.check_hostname = False"},
        ],
        "packages": [["cborlite", "1.9.2", "1.9.2"], ["netshim", "0.3.0", None]],
    },
}

ADVISORIES = [
    {"id": "DEMO-ADV-014", "package": "tokenkit", "fixed": "2.0.3", "severity": "high",
     "text": "accepts a token signed with the wrong algorithm"},
    {"id": "DEMO-ADV-022", "package": "vision-rt", "fixed": "0.8.0", "severity": "medium",
     "text": "crashes on a malformed camera frame"},
]

KEYS = {
    "fw-2026": {"use": "robot software", "held": "hardware module, two people to use", "state": "active", "expires": "2027-06-30"},
    "svc-2026": {"use": "backend images", "held": "cloud key service, pipeline identity only", "state": "active", "expires": "2027-03-31"},
    "fw-2023": {"use": "robot software (old)", "held": "file on a build server", "state": "revoked", "expires": "2025-12-31"},
}

SITES = ["Cedar Wing", "North Tower", "Harbor Clinic", "Lakeside"]
