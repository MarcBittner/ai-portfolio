"""One invented day at a therapy marketplace. Every person, account, address and event is made up."""

PROD = "111122223333"
OUTSIDE = "999988887777"
OFFICE_IP = "203.0.113.10"
BAD_IP = "198.51.100.77"


def _e(i, time, source, actor, action, **detail):
    return {"id": i, "time": time, "source": source, "actor": actor, "action": action, "detail": detail}


EVENTS = [
    _e("E01", "08:02", "cloudtrail", "ci-deploy", "AssumeRole", role="deploy", ip=OFFICE_IP, mfa=True),
    _e("E02", "08:40", "edr", "sam.ortiz", "ProcessStart", host="LT-SUP-14", process="invoice_viewer.app", signed=False, reads="browser cookie store"),
    _e("E03", "08:41", "network", "sam.ortiz", "Connect", host="LT-SUP-14", dest=BAD_IP, bytes_out=2_400_000),
    _e("E04", "09:15", "cloudtrail", "ana.ruiz", "ConsoleLogin", ip=OFFICE_IP, mfa=True),
    _e("E05", "09:58", "cloudtrail", "sam.ortiz", "AssumeRoleWithSAML", role="support-admin", ip=BAD_IP, mfa=True, usual_ip=OFFICE_IP),
    _e("E06", "10:03", "cloudtrail", "sam.ortiz", "ListSecrets", ip=BAD_IP, role="support-admin"),
    _e("E07", "10:05", "cloudtrail", "sam.ortiz", "CreateAccessKey", ip=BAD_IP, for_user="svc-reporting"),
    _e("E08", "10:11", "cloudtrail", "svc-reporting", "StopLogging", ip=BAD_IP, trail="org-trail"),
    _e("E09", "10:20", "cloudtrail", "svc-reporting", "CreateDBSnapshot", ip=BAD_IP, db="session-notes", holds_patient_data=True),
    _e("E10", "10:24", "cloudtrail", "svc-reporting", "ModifyDBSnapshotAttribute", ip=BAD_IP, db="session-notes", shared_with=OUTSIDE, holds_patient_data=True),
    _e("E11", "11:00", "cloudtrail", "backup-job", "CreateDBSnapshot", ip=OFFICE_IP, db="session-notes", holds_patient_data=True),
    _e("E12", "11:02", "cloudtrail", "backup-job", "ModifyDBSnapshotAttribute", ip=OFFICE_IP, db="session-notes", shared_with=PROD, holds_patient_data=True),
    _e("E13", "11:30", "edr", "ana.ruiz", "ProcessStart", host="LT-ENG-02", process="terraform", signed=True, reads="project files"),
    _e("E14", "11:45", "cloudtrail", "ana.ruiz", "CreateAccessKey", ip=OFFICE_IP, for_user="ana.ruiz"),
]

ATTACK = {"E02", "E03", "E05", "E06", "E07", "E08", "E09", "E10"}

# Which identity handed control to which: this is what joins separate alerts into one incident.
LINKS = {"svc-reporting": "sam.ortiz"}
