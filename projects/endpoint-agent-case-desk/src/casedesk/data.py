"""Invented partners, cases and log lines. Times are hours before the desk's fixed clock."""

ROLLBACK = """2026-12-22 {t}:02 RMM agent: upgrade to 24.3.1 started from 24.2.0
2026-12-22 {t}:40 MsiInstaller: error 1603, RmmAgent.Core.dll file in use
2026-12-22 {t}:41 RMM agent: upgrade to 24.3.1 rolled back
2026-12-22 {t}:58 Service Control Manager: RMMAgent Stopped"""


def case(cid, partner, device, subject, priority, owner, opened, updated, log):
    return {"id": cid, "partner": partner, "device": device, "subject": subject, "priority": priority,
            "owner": owner, "opened_h": opened, "updated_h": updated, "log": log}


CASES = [
    case("C-1041", "Northgate IT", "FS01 (Windows Server 2019)", "File server shows offline since last night",
         "urgent", "Junior A", 9, 5, """2026-12-22 01:12:09 Bitdefender: quarantined C:\\Program Files\\RmmAgent\\RmmAgent.exe
2026-12-22 01:12:11 Service Control Manager: RMMAgent terminated unexpectedly
2026-12-22 01:14:00 Service state: RMMAgent Stopped
2026-12-22 01:14:00 Service state: EPSecurityService Running"""),
    case("C-1042", "Bluefin Managed", "APP02 (Windows Server 2022)", "Agent upgrade leaves server unmanaged",
         "high", "Junior B", 6, 2, ROLLBACK.format(t="09:10")),
    case("C-1043", "Cedar Ridge Tech", "WS-117 (Windows 11)", "Devices drop out after last night's update",
         "high", "Junior A", 30, 28, ROLLBACK.format(t="02:31")),
    case("C-1044", "Harbor MSP", "DC01 (Windows Server 2022)", "Domain controller lost remote control",
         "urgent", "You", 3, 1, ROLLBACK.format(t="12:05")),
    case("C-1045", "Pinecrest Systems", "WS-042 (Windows 11)", "Accounting workstation very slow, fans loud",
         "normal", "Junior B", 26, 25, """2026-12-22 08:00:01 Service state: EPSecurityService Running
2026-12-22 08:00:01 Service state: SentinelAgent Running
2026-12-22 08:04:19 Performance: CPU 97 percent for 10 minutes
2026-12-22 08:06:40 SentinelOne: file lock wait on QuickLedger.exe"""),
    case("C-1046", "Ledgerline IT", "SQL03 (Windows Server 2016)", "Monthly patches failing", "normal", "Junior A",
         20, 4, """2026-12-22 03:00:11 Patch: KB5048654 download complete
2026-12-22 03:07:52 Patch: install failed 0x80070070
2026-12-22 03:07:53 Disk: C: 0.4 GB free of 80 GB"""),
    case("C-1047", "Northgate IT", "All 38 devices, branch office", "Whole branch office shows offline",
         "urgent", "You", 2, 1, """2026-12-22 14:02:10 RMM agent: check-in failed, 407 Proxy Authentication Required
2026-12-22 14:07:10 RMM agent: check-in failed, 407 Proxy Authentication Required
2026-12-22 14:07:11 Service state: RMMAgent Running"""),
    case("C-1048", "Harbor MSP", "LT-009 (Windows 11)", "New laptop missing from security console", "normal",
         "Junior B", 12, 10, """2026-12-22 04:20:05 SentinelAgent: registration failed, site token rejected
2026-12-22 04:20:05 Service state: SentinelAgent Running"""),
    case("C-1049", "Bluefin Managed", "PSA reports", "Scheduled report shows times one hour off", "normal",
         "Junior A", 40, 31, """2026-12-22 06:00:00 Report scheduler: weekly summary sent
2026-12-22 06:00:02 Report scheduler: time zone UTC-05:00"""),
]
