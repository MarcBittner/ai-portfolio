"""Invented customers and overnight job results. Ages are hours before the start of the shift."""

CUSTOMERS = {
    "harbor": "Harbor Dental Group",
    "maple": "Maple Ridge Schools",
    "quarry": "Quarry Stone Legal",
    "tidewater": "Tidewater Freight",
}


def _job(jid, customer, system, kind, rpo, age, result, message, repo, fails=0, restore_days=30):
    return {
        "id": jid, "customer": customer, "system": system, "kind": kind, "rpo_hours": rpo,
        "last_good_hours": age, "result": result, "message": message, "repo_used_pct": repo,
        "failed_runs": fails, "restore_tested_days": restore_days,
    }


JOBS = [
    _job("j1", "harbor", "HDG-SQL01 patient database", "virtual machine", 24, 51, "Failed",
         "Snapshot could not be created: VSS writer timed out", 71, fails=2, restore_days=41),
    _job("j2", "harbor", "HDG-FS01 file server", "files", 24, 7, "Warning",
         "3 files skipped because they were open", 71, restore_days=20),
    _job("j3", "maple", "MRS-DC01 domain controller", "virtual machine", 24, 31, "Failed",
         "Backup repository is out of space", 97, fails=1, restore_days=64),
    _job("j4", "maple", "Staff mailboxes", "mail", 24, 9, "Success", "Completed", 62, restore_days=12),
    _job("j5", "quarry", "QSL-APP01 case management", "virtual machine", 12, 6, "Success",
         "Completed", 93, restore_days=118),
    _job("j6", "quarry", "Partner laptops", "endpoint", 48, 75, "Failed",
         "Agent has not checked in", 55, fails=3, restore_days=27),
    _job("j7", "tidewater", "TWF-ERP01 dispatch database", "virtual machine", 4, 3, "Success",
         "Completed", 58, restore_days=16),
    _job("j8", "tidewater", "TWF-FS02 warehouse scans", "files", 24, 26, "Failed",
         "Network path to the storage target not found", 58, fails=1, restore_days=33),
]
