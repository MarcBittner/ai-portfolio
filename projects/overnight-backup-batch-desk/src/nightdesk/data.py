"""One invented Thursday night: alerts, procedures, the batch chain and the backup list."""

START = 7 * 60 + 40  # minutes after the 18:00 MST shift start: 01:40

CAUSES = {
    "vss": "A Windows volume shadow copy (VSS) writer failed",
    "disk": "A drive the job writes to is full",
    "agent": "The backup agent on the server is not answering",
    "partial": "A job stopped after committing part of its work",
    "deleted": "A file was deleted and needs restoring",
    "unknown": "No cause this desk has a procedure for",
}

RUNBOOKS = {
    "vss": {"title": "RB-101 Failed VSS writer", "steps": [
        ("check", "Confirm the writer state", "vssadmin list writers", 5,
         "SqlServerWriter: State [8] Failed. Last error: Non-retryable error. SQL Writer service is running."),
        ("fix", "Restart the SQL Writer service", "Restart-Service -Name SQLWriter; vssadmin list writers", 5,
         "SqlServerWriter: State [1] Stable. Last error: No error."),
        ("recover", "Start the backup again from the Avamar console", "", 15,
         "Activity completed. 1 of 1 databases protected."),
    ]},
    "disk": {"title": "RB-204 Batch staging drive full", "steps": [
        ("check", "Check free space on the job's drive", "Get-PSDrive -Name E", 5,
         "E: used 499.8 GB, free 0.2 GB. E:\\staging\\archive holds 180 GB older than 14 days."),
        ("fix", "Move staging files older than 14 days to the archive share",
         ("Get-ChildItem E:\\staging\\archive | Where-Object LastWriteTime -lt (Get-Date).AddDays(-14) | "
         "Move-Item -Destination \\\\ARCHIVE-01\\staging"), 15, "E: free 180.2 GB."),
        ("recover", "Rerun the failed job in Control-M", "", 0, "Rerun ordered. The job is executing."),
    ]},
    "agent": {"title": "RB-102 Backup agent not answering", "steps": [
        ("check", "Test the agent port and service",
         "Test-NetConnection -ComputerName HR-FS-01 -Port 28002; Get-Service -ComputerName HR-FS-01 avagent", 5,
         "TcpTestSucceeded: False. avagent: Stopped."),
        ("fix", "Start the agent service", "Get-Service -ComputerName HR-FS-01 avagent | Start-Service", 5,
         "avagent: Running. TcpTestSucceeded: True."),
        ("recover", "Start the backup again from the Avamar console", "", 20,
         "Activity completed. 612 GB protected."),
    ]},
    "partial": {"title": "RB-290 Job stopped part way: do not rerun", "steps": [
        ("check", "Read how far the job got", "", 5,
         "4,812 of 9,000 payments are marked sent. A rerun starts again at payment 1."),
    ]},
    "deleted": {"title": "RB-310 File restore", "steps": [
        ("check", "Confirm when the file was deleted", "", 5,
         "File server audit: deleted Thursday 16:25 by a user in Finance."),
        ("fix", "Pick a restore point from before the deletion", "", 0, ""),
        ("recover", "Restore to an alternate folder and have the requester open it", "", 20,
         "Restored to \\\\FIN-FS-01\\restore\\close. The requester opened the workbook."),
    ]},
}

# Restores must come from a good backup taken before the file was lost.
RESTORE_POINTS = [
    {"id": "thu-2100", "label": "Thu 21:00 backup, completed", "good": True, "before": False},
    {"id": "wed-2100", "label": "Wed 21:00 backup, completed", "good": True, "before": True},
    {"id": "tue-2100", "label": "Tue 21:00 backup, completed", "good": True, "before": True},
    {"id": "wed-1200", "label": "Wed 12:00 backup, failed", "good": False, "before": True},
]

INCIDENTS = [
    {"id": "INC-1", "priority": "P1", "system": "Avamar", "server": "FIN-SQL-02", "cause": "vss", "raised": "00:52",
     "title": "SQL backup of the finance database failed", "log": [
         "00:48 avsql Starting backup of instance FIN-SQL-02\\LEDGER",
         "00:50 avsql Snapshot requested from VSS",
         "00:51 avsql Error: VSS writer SqlServerWriter is in a failed state",
         "00:52 avsql Backup failed: no databases protected"]},
    {"id": "INC-2", "priority": "P1", "system": "Control-M", "server": "ETL-APP-01", "cause": "disk", "raised": "01:31",
     "title": "GL_POST_LOAD ended not OK, month-end reports wait on it", "log": [
         "01:12 GL_POST_LOAD started on ETL-APP-01",
         "01:30 bulk load: There is not enough space on the disk (E:\\staging)",
         "01:31 GL_POST_LOAD ended not OK, exit code 1. Loaded rows rolled back",
         "01:31 GL_RECON and GL_REPORT waiting on condition GL_POST_LOAD_OK"]},
    {"id": "INC-3", "priority": "P2", "system": "Avamar", "server": "HR-FS-01", "cause": "agent", "raised": "23:05",
     "title": "HR file server missed its backup window", "log": [
         "23:00 schedule HR nightly started",
         "23:05 HR-FS-01: client not responding on the agent port",
         "23:05 activity timed out before it started"]},
    {"id": "INC-4", "priority": "P2", "system": "Control-M", "server": "PAY-APP-01", "cause": "partial",
     "raised": "01:02", "title": "PAY_SETTLE stopped part way through", "log": [
         "00:40 PAY_SETTLE started",
         "01:01 connection to the bank gateway reset after 4,812 of 9,000 payments committed",
         "01:02 PAY_SETTLE ended not OK. Job has no restart point"]},
    {"id": "INC-5", "priority": "P2", "system": "Restore request", "server": "FIN-FS-01", "cause": "deleted",
     "raised": "00:15", "title": "Restore the deleted month-end close workbook", "log": [
         "00:15 ticket: close_workbook.xlsx is missing from the Finance share",
         "00:15 ticket: needed by the 08:00 close meeting"]},
    {"id": "INC-6", "priority": "P2", "system": "Cloud", "server": "az-rpt-vm-03", "cause": "unknown",
     "raised": "01:20", "title": "Cloud reporting VM raises a critical alert", "log": [
         "01:18 monitor: heartbeat lost from az-rpt-vm-03",
         "01:20 platform event: allocation failed in the region, redeploy did not complete"]},
]

TEAMS = ["Database on call", "Payments application on call", "Cloud platform on call", "Backup engineering"]
OWNERS = {"partial": "Payments application on call", "unknown": "Cloud platform on call"}

# name, minutes, depends on
CHAIN = [("GL_EXTRACT", 0, None), ("GL_POST_LOAD", 55, "GL_EXTRACT"),
         ("GL_RECON", 50, "GL_POST_LOAD"), ("GL_REPORT", 35, "GL_RECON")]
SLA = 10 * 60 + 30  # 04:30

# 42 backup jobs scheduled tonight; three of them are incidents above.
PREFIXES = ["APP", "WEB", "SQL", "FS", "DC", "PRINT"]
BACKUPS = [f"OPS-{PREFIXES[i % 6]}-{i // 6 + 1:02d}" for i in range(40)]
PAST_NIGHTS = [  # night, incidents, backups failed
    ("Thu", 7, 3), ("Fri", 5, 1), ("Sat", 4, 2), ("Sun", 3, 1), ("Mon", 8, 4), ("Tue", 6, 2), ("Wed", 5, 2)]
