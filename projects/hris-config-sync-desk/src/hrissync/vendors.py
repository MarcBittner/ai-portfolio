"""Stand-in vendor APIs with the failures real ones produce. All people are invented."""

import copy

_PEOPLE = [
    ("E-1001", "Ana", "Okafor", "Engineering", "Staff Engineer", None, "full_time", "2019-04-01", "active", "182000.00"),
    (
        "E-1002",
        "Ben",
        "Larsen",
        "Engineering",
        "Engineering Manager",
        None,
        "full_time",
        "2018-09-17",
        "active",
        "201000.00",
    ),
    (
        "E-1003",
        "Carmen",
        "Diaz",
        "Engineering",
        "Software Engineer",
        "E-1002",
        "full_time",
        "2022-01-10",
        "active",
        "141500.00",
    ),
    (
        "E-1004",
        "Dev",
        "Patel",
        "Engineering",
        "Software Engineer",
        "E-1002",
        "full_time",
        "2023-06-05",
        "leave",
        "138000.00",
    ),
    ("E-1005", "Elena", "Rossi", "People", "HR Business Partner", None, "full_time", "2020-02-24", "active", "118000.00"),
    ("E-1006", "Farid", "Haddad", "People", "Recruiter", "E-1005", "full_time", "2024-03-11", "active", "96000.00"),
    ("E-1007", "Grace", "Kim", "Finance", "Controller", None, "full_time", "2017-11-06", "active", "176000.00"),
    ("E-1008", "Hugo", "Silva", "Finance", "Payroll Specialist", "E-1007", "part_time", "2021-08-30", "active", "61000.00"),
    ("E-1009", "Iris", "Nakamura", "Sales", "Account Executive", None, "full_time", "2022-05-16", "active", "112000.00"),
    ("E-1010", "Jonas", "Weber", "Sales", "Sales Engineer", "E-1009", "full_time", "2023-02-27", "active", "134000.00"),
    ("E-1011", "Kofi", "Mensah", "Sales", "SDR", "E-1009", "full_time", "2021-02-30", "active", "72000.00"),
    ("E-1012", "Lena", "Novak", "Customer Success", "CS Lead", None, "full_time", "2020-07-13", "active", "121000.00"),
    ("E-1013", "Mateo", "Cruz", "Customer Success", "CS Manager", "E-1012", "full_time", "2024-09-03", "active", "99000.00"),
    ("E-1014", "Nadia", "Petrova", "Product", "Product Manager", None, "full_time", "2021-10-04", "active", "158000.00"),
    ("E-1015", "Omar", "Aziz", "Product", "Designer", "E-1014", "contractor", "2025-01-06", "active", "104000.00"),
    ("E-1016", "Priya", "Shah", "Engineering", "Data Engineer", "E-1002", "full_time", "2024-11-18", "active", "149000.00"),
    ("E-1017", "Quinn", "Murphy", "Engineering", "Intern", "E-1002", "intern", "2025-06-09", "active", "52000.00"),
    ("E-1018", "Rosa", "Alvarez", "Finance", "Analyst", "E-1007", "full_time", "2016-03-21", "terminated", "88000.00"),
    ("E-1019", "Sam", "Ito", "Sales", "Account Executive", "E-1009", "full_time", "2025-04-14", "active", "110000.00"),
    (
        "E-1020",
        "Tara",
        "Byrne",
        "People",
        "People Ops Generalist",
        "E-1005",
        "full_time",
        "2023-12-04",
        "active",
        "84000.00",
    ),
]
_FREQ = {"part_time": "biweekly", "intern": "biweekly", "contractor": "monthly"}


def hris_records() -> list[dict]:
    out = []
    for eid, first, last, dept, title, mgr, etype, hire, status, _salary in _PEOPLE:
        rec = {
            "id": eid,
            "name": {"first": first, "last": last},
            "workEmail": f"{first.lower()}.{last.lower()}@example.com",
            "org": {"department": dept, "title": title, "managerId": mgr},
            "employment": {"type": etype, "hireDate": hire, "status": status},
        }
        if mgr is None:
            del rec["org"]["managerId"]
        if eid == "E-1013":
            del rec["workEmail"]
        out.append(rec)
    return out


def payroll_records() -> list[dict]:
    out = []
    for i, (eid, first, last, _d, _t, _m, etype, _h, status, salary) in enumerate(_PEOPLE):
        if status == "terminated":
            continue
        rec = {
            "emp_no": eid,
            "legal_name": f"{last}, {first}",
            "base_pay": salary,
            "pay_cycle": _FREQ.get(etype, "semimonthly"),
        }
        if i >= 10:
            rec["annual_base_pay"] = rec.pop("base_pay")
        out.append(rec)
    out.append({"emp_no": "E-1099", "legal_name": "Vance, Uma", "base_pay": "90000.00", "pay_cycle": "semimonthly"})
    return out


ATS_SAMPLE = [
    {
        "employeeNumber": "E-2001",
        "candidate": {"givenName": "Wei", "familyName": "Zhang", "emailAddress": "Wei.Zhang@Example.com"},
        "job": {"department": "Engineering", "title": "Platform Engineer", "requisition": "REQ-311"},
        "offer": {"startOn": "03/02/2026", "employmentType": "Full-time", "salary": {"amount": "146000", "currency": "USD"}},
    },
    {
        "employeeNumber": "E-2002",
        "candidate": {"givenName": "Yara", "familyName": "Haddad", "emailAddress": "yara.haddad@example.com"},
        "job": {"department": "Sales", "title": "Account Executive", "requisition": "REQ-298"},
        "offer": {"startOn": "02/16/2026", "employmentType": "Full-time", "salary": {"amount": "108000", "currency": "USD"}},
    },
    {
        "employeeNumber": "E-2003",
        "candidate": {"givenName": "Zoe", "familyName": "Martin", "emailAddress": "zoe.martin@example.com"},
        "job": {"department": "Product", "title": "Designer", "requisition": "REQ-305"},
        "offer": {"startOn": "03/09/2026", "employmentType": "Contractor", "salary": {"amount": "98000", "currency": "USD"}},
    },
]


class Response:
    def __init__(self, status: int, records=None, next_page=None, retry_after: int = 0, error: str = ""):
        self.status, self.records, self.next_page, self.retry_after, self.error = (
            status,
            records or [],
            next_page,
            retry_after,
            error,
        )


class Vendor:
    """Paged source. `faults` maps (page, attempt) to a failure the first time that page is asked for."""

    auth = "api_key"

    def __init__(self, records: list[dict], page_size: int, faults: dict | None = None):
        self.records, self.page_size, self.faults = records, page_size, faults or {}
        self.tokens_issued = 0
        self._attempts: dict[int, int] = {}

    def issue_token(self) -> str:
        self.tokens_issued += 1
        return f"tok-{self.tokens_issued}"

    def start_run(self):
        self._attempts = {}

    def get(self, page: int, token: str) -> Response:
        n = self._attempts[page] = self._attempts.get(page, 0) + 1
        fault = self.faults.get((page, n))
        if fault == "expired":
            return Response(401, error="token expired")
        if fault == "429":
            return Response(429, retry_after=2, error="rate limited")
        if fault in ("500", "503"):
            return Response(int(fault), error="upstream error")
        start = page * self.page_size
        chunk = copy.deepcopy(self.records[start : start + self.page_size])
        nxt = page + 1 if start + self.page_size < len(self.records) else None
        return Response(200, chunk, nxt)


class OAuthVendor(Vendor):
    auth = "oauth2"


def make_vendors() -> dict[str, Vendor]:
    return {
        "hris": OAuthVendor(hris_records(), 8, {(1, 1): "expired", (2, 1): "429"}),
        "payroll": Vendor(payroll_records(), 10, {(1, 1): "500", (1, 2): "503"}),
        "ats": Vendor(copy.deepcopy(ATS_SAMPLE), 10),
    }


CONFIGS = {
    "hris": {
        "name": "hris",
        "label": "HRIS (REST, OAuth2 client credentials, cursor pages of 8)",
        "vendor": "hris",
        "auth": "oauth2",
        "key": "employee_id",
        "can_create": True,
        "owns": [
            "first_name",
            "last_name",
            "email",
            "department",
            "title",
            "manager_id",
            "employment_type",
            "start_date",
            "status",
        ],
        "retry": {"max_attempts": 4, "backoff_s": [1, 2, 4]},
        "fields": [
            {"target": "employee_id", "source": "id", "transform": "trim"},
            {"target": "first_name", "source": "name.first", "transform": "trim"},
            {"target": "last_name", "source": "name.last", "transform": "trim"},
            {"target": "email", "source": "workEmail", "transform": "lower"},
            {"target": "department", "source": "org.department", "transform": "trim"},
            {"target": "title", "source": "org.title", "transform": "trim"},
            {"target": "manager_id", "source": "org.managerId", "transform": "trim"},
            {"target": "employment_type", "source": "employment.type", "transform": "enum"},
            {"target": "start_date", "source": "employment.hireDate", "transform": "date:%Y-%m-%d"},
            {"target": "status", "source": "employment.status", "transform": "enum"},
        ],
        "enums": {"status": {"leave": "ON_LEAVE"}},
    },
    "payroll": {
        "name": "payroll",
        "label": "Payroll (REST, API key, offset pages of 10)",
        "vendor": "payroll",
        "auth": "api_key",
        "key": "employee_id",
        "can_create": False,
        "owns": ["annual_salary_cents", "pay_frequency"],
        "retry": {"max_attempts": 4, "backoff_s": [1, 2, 4]},
        "fields": [
            {"target": "employee_id", "source": "emp_no", "transform": "trim"},
            {"target": "annual_salary_cents", "source": "base_pay", "transform": "dollars_to_cents", "required": True},
            {"target": "pay_frequency", "source": "pay_cycle", "transform": "enum"},
        ],
    },
}
