"""One invented Monday in close week."""

from datetime import date, datetime

from .models import Calendar, Desk, Imported, Person, Transport

SENIOR, SECOND, VENDOR = "Senior developer", "Second developer", "Vendor developer"
GL, AP, INTERFACES = "GL analyst", "Payables analyst", "Interface analyst"
CONTROLLER, AP_LEAD, RELEASE = "Controller", "Payables lead", "Release manager"


def at(day: int, hour: int) -> datetime:
    return datetime(2026, 9, day, hour)


def sample() -> Desk:
    def t(n, title, day, hour, developer, objects, watcher, watch, miss, **kw):
        return Transport(id=f"FDVK900{n}", title=title, released=at(day, hour), developer=developer, objects=objects.split(),
                         watcher=watcher, watch_hours=watch, miss_cost=miss, **{"test": "passed", **kw})

    def p(n, title, day, hour, objects):
        return Imported(id=f"FDVK900{n}", title=title, released=at(day, hour), objects=objects.split())

    return Desk(
        calendar=Calendar(first=date(2026, 9, 28), second=date(2026, 9, 29), freeze=date(2026, 9, 30), reopen=date(2026, 10, 8), nights=1),
        queue=[
            t(401, "Accrual for unreported claims, split by plan", 14, 16, SECOND, "ZFI_CLAIM_POST ZFI_IBNR_ACCR", GL, 6, 9_000,
              test="open", test_due=date(2026, 10, 2), approver=CONTROLLER, in_close=True, rework_hours=12),
            t(406, "Table for remittance codes", 16, 11, SENIOR, "ZTFI_REMIT", AP, 1, 1_500, approver=AP_LEAD, rework_hours=2),
            t(409, "Provider payment file: stop paying lines twice", 17, 15, SENIOR, "ZFI_CLAIM_POST ZFI_PAYFILE", AP, 6, 40_000,
              day_cost=2_400, approver=AP_LEAD, uses=["ZTFI_REMIT"], rework_hours=10),
            t(411, "Premium revenue: new product codes", 18, 10, SENIOR, "ZFI_PREM_REV", GL, 5, 22_000, approver=CONTROLLER,
              in_close=True, rework_hours=8),
            t(413, "Cost center report layout", 18, 17, VENDOR, "ZCO_CCTR_REP", GL, 2, 2_400, approver=VENDOR, rework_hours=3),
            t(416, "Shared class for parallel jobs", 21, 9, VENDOR, "ZCL_FI_PARALLEL", INTERFACES, 1, 0, test="open",
              test_due=date(2026, 9, 29), approver=RELEASE, rework_hours=4),
            t(418, "Claims interface: retry after a time-out", 21, 14, SECOND, "ZIF_CLAIM_IN", INTERFACES, 8, 18_000,
              approver=RELEASE, rework_hours=5),
            t(420, "Month-end allocation in parallel jobs", 22, 13, VENDOR, "ZCO_ALLOC", GL, 8, 12_000, approver=CONTROLLER,
              uses=["ZCL_FI_PARALLEL"], in_close=True, rework_hours=6),
            t(425, "Supplier master: tax form check", 23, 10, SECOND, "ZAP_TAXFORM", AP, 4, 4_500, approver=AP_LEAD, rework_hours=3),
            t(427, "Open items tile", 24, 12, VENDOR, "ZFI_OPENITEMS", GL, 2, 800, test="failed", approver=CONTROLLER, rework_hours=4),
            t(429, "Bank statement: format the bank sends from 1 October", 25, 11, SECOND, "ZFI_BANKSTMT", GL, 6, 30_000,
              approver=CONTROLLER, rework_hours=5),
        ],
        production=[
            p(312, "Claim posting, yearly release", 3, 9, "ZFI_CLAIM_POST ZFI_IBNR_ACCR ZFI_PAYFILE"),
            p(318, "Premium revenue, yearly release", 4, 9, "ZFI_PREM_REV"),
            p(320, "Allocation and reports, yearly release", 4, 15, "ZCO_ALLOC ZCO_CCTR_REP ZFI_BANKSTMT"),
            p(324, "Interfaces, yearly release", 7, 9, "ZIF_CLAIM_IN ZAP_TAXFORM ZFI_OPENITEMS"),
            p(415, "Emergency fix: revenue posted to the wrong month", 22, 18, "ZFI_PREM_REV"),
        ],
        team=[
            Person(name=SENIOR, hours=40, close_hours=8, incident_hours=20),
            Person(name=SECOND, hours=40, close_hours=6, incident_hours=22),
            Person(name=VENDOR, hours=24, close_hours=0, incident_hours=14),
            Person(name=GL, hours=40, close_hours=24, incident_hours=2),
            Person(name=AP, hours=40, close_hours=18, incident_hours=6),
            Person(name=INTERFACES, hours=40, close_hours=10, incident_hours=16),
        ],
    )
