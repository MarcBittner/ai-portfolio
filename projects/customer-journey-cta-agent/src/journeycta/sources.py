"""Invented source systems, each with its own field names, shaped loosely like the real products."""

from datetime import UTC, datetime, timedelta


def extract(now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)

    def ago(**kw) -> str:
        return (now - timedelta(**kw)).isoformat(timespec="seconds")

    def day(n: int) -> str:
        return (now + timedelta(days=n)).date().isoformat()

    def account(i, name, domain, arr, renew, stage, csm):
        return {"Id": f"001-{i}", "Name": name, "Website": f"https://www.{domain}", "ARR__c": arr,
                "RenewalDate__c": day(renew), "JourneyStage__c": stage, "OwnerEmail": csm}

    def case(n, domain, priority, status, age, subject, contact):
        return {"CaseNumber": f"CS-{n}", "account_domain": domain, "Priority": priority, "Status": status,
                "CreatedDate": ago(days=age), "Subject": subject, "ContactEmail": contact}

    def health(i, score, prev, active, seats, hours):
        return {"Gsid": f"GS-{i}", "SfdcAccountId": f"001-{i}", "CurrentScore": score, "Score30dAgo": prev,
                "ActiveUsers30d": active, "LicensedSeats": seats, "LastSyncedAt": ago(hours=hours)}

    def course(n, email, name, done):
        return {"enrollmentId": f"LMS-{n}", "learnerEmail": email, "course": name,
                "completedAt": ago(days=done) if done is not None else None}

    def plan(i, domain, done, total, blocked, stuck):
        return {"planId": f"EA-{i}", "accountDomain": domain, "stepsDone": done, "stepsTotal": total,
                "blockedStep": blocked, "daysStuck": stuck}

    return {
        "crm": [
            account(101, "Juniper Dental Partners", "juniperdental.example", 48000, 52, "Adoption", "priya@vendor.example"),
            account(102, "Northwind Logistics", "northwindlog.example", 96000, 210, "Onboarding", "diego@vendor.example"),
            account(103, "Cobalt Charter Schools", "cobaltschools.example", 61000, 71, "Renewal", "priya@vendor.example"),
            account(104, "Harbor Point Clinics", "harborpoint.example", 39000, 140, "Adoption", "sam@vendor.example"),
            account(105, "Meridian Craft Foods", "meridianfoods.example", 27000, 300, "Adoption", "diego@vendor.example"),
            account(106, "Lakeside Builders", "lakesidebuild.example", 33000, 260, "Adoption", "sam@vendor.example"),
        ],
        "support": [
            case(5001, "juniperdental.example", "High", "Open", 9, "Payroll export fails since last release",
                 "office@juniperdental.example"),
            case(5002, "juniperdental.example", "High", "Open", 4, "Manager approvals not syncing",
                 "hr@juniperdental.example"),
            case(5003, "northwindlog.example", "Medium", "Open", 3, "SSO setup question", "it@northwindlog.example"),
            case(5004, "cobaltschools.example", "Low", "Closed", 40, "Report formatting", "ops@cobaltschools.example"),
            case(5005, "gmail.example", "High", "Open", 2, "Cannot log in", "j.doe@gmail.example"),
        ],
        "success": [
            health(101, 46, 74, 11, 40, 5),
            health(102, 68, 70, 6, 120, 3),
            health(103, 81, 79, 52, 60, 2),
            health(104, 72, 73, 14, 35, 190),
            health(105, 88, 82, 29, 30, 4),
            health(106, 77, 76, 21, 34, 6),
        ],
        "training": [
            course(1, "hr@juniperdental.example", "Admin basics", 120),
            course(2, "office@juniperdental.example", "Payroll setup", None),
            course(3, "it@northwindlog.example", "Admin basics", None),
            course(4, "ops@cobaltschools.example", "Admin basics", 200),
            course(5, "ops@cobaltschools.example", "Performance reviews", 30),
            course(6, "people@meridianfoods.example", "Admin basics", 15),
            course(7, "people@meridianfoods.example", "Reporting", 8),
        ],
        "onboarding": [
            plan(102, "northwindlog.example", 3, 9, "Import employee records", 16),
        ],
    }
