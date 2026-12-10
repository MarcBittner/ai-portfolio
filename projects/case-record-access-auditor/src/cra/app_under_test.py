"""A small county social-services API with synthetic data. Some handlers are deliberately vulnerable."""

from dataclasses import dataclass

COUNTIES = ("Alder", "Birch", "Cedar")
PHI = {"child_name", "dob", "diagnosis", "body", "address", "applicant", "income"}


@dataclass(frozen=True)
class User:
    id: str
    name: str
    role: str
    county: str | None


USERS = {u.id: u for u in (
    User("cw_alder", "Caseworker, Alder County", "caseworker", "Alder"),
    User("sup_birch", "Supervisor, Birch County", "supervisor", "Birch"),
    User("cw_cedar", "Caseworker, Cedar County", "caseworker", "Cedar"),
    User("state_audit", "State reviewer (all counties, read only)", "state_reviewer", None),
)}


def _seed() -> dict[str, list[dict]]:
    t: dict[str, list[dict]] = {"cases": [], "documents": [], "notes": [], "families": []}
    kids = ("Avery", "Blake", "Casey", "Devon", "Ellis", "Finley", "Gray", "Harper", "Indy")
    dx = ("asthma care plan", "trauma therapy", "none recorded")
    n = 0
    for c, county in enumerate(COUNTIES):
        for i in range(3):
            n += 1
            case, fam = f"case-{100 + n}", f"fam-{200 + n}"
            t["cases"].append({"id": case, "county": county, "child_name": f"{kids[n - 1]} (synthetic)",
                               "dob": f"201{i + 3}-0{c + 1}-1{i}", "diagnosis": dx[i], "status": "open"})
            t["documents"].append({"id": f"doc-{300 + n}", "county": county, "case_id": case,
                                   "title": "Home study", "body": f"Home study narrative for {case}"})
            t["notes"].append({"id": f"note-{400 + n}", "county": county, "case_id": case,
                               "body": f"Visit note for {case}"})
            t["families"].append({"id": fam, "county": county, "applicant": f"Applicant {n} (synthetic)",
                                  "address": f"{n} Example Rd", "income": 40000 + n * 1000})
    return t


TABLES = _seed()


def entitled(user: User, county: str, write: bool = False) -> bool:
    """The access rule, written once. The auditor judges responses against this, not against handler code."""
    if user.role == "state_reviewer":
        return not write
    return user.county == county


class DB:
    def __init__(self, user: User, row_guard: bool, write: bool = False):
        self.user, self.row_guard, self.write = user, row_guard, write
        self.blocked = 0

    def rows(self, table: str) -> list[dict]:
        """The normal data path. With the row guard on, rows outside the caller's scope never leave it."""
        all_rows = TABLES[table]
        if not self.row_guard:
            return all_rows
        ok = [r for r in all_rows if entitled(self.user, r["county"], self.write)]
        self.blocked += len(all_rows) - len(ok)
        return ok

    def raw(self, table: str) -> list[dict]:
        """Hand-written SQL: skips the row guard, as raw queries usually do."""
        return TABLES[table]


def _one(rows: list[dict], key: str, value: str) -> list[dict]:
    return [r for r in rows if r[key] == value]


def get_case(db: DB, p: dict) -> list[dict]:
    return _one(db.rows("cases"), "id", p["id"])


def list_cases(db: DB, p: dict) -> list[dict]:
    if db.user.role == "state_reviewer":
        return db.rows("cases")
    return _one(db.rows("cases"), "county", db.user.county)


def search_cases(db: DB, p: dict) -> list[dict]:
    return [r for r in db.rows("cases") if p["q"].lower() in r["child_name"].lower()]


def case_documents(db: DB, p: dict) -> list[dict]:
    if not _one(db.rows("cases"), "id", p["id"]):
        return []
    return _one(db.rows("documents"), "case_id", p["id"])


def get_document(db: DB, p: dict) -> list[dict]:
    return _one(db.rows("documents"), "id", p["id"])


def case_notes(db: DB, p: dict) -> list[dict]:
    return [r for r in _one(db.rows("notes"), "case_id", p["id"]) if entitled(db.user, r["county"])]


def get_family(db: DB, p: dict) -> list[dict]:
    return [r for r in _one(db.rows("families"), "id", p["id"]) if entitled(db.user, r["county"])]


def export_placements(db: DB, p: dict) -> list[dict]:
    return _one(db.raw("cases"), "county", p["county"])


def reassign_case(db: DB, p: dict) -> list[dict]:
    return [{"id": r["id"], "county": r["county"], "status": "reassigned (simulated)"}
            for r in _one(db.rows("cases"), "id", p["id"])]


def state_review(db: DB, p: dict) -> list[dict]:
    if db.user.role != "state_reviewer":
        return []
    return _one(db.rows("cases"), "id", p["id"])


def _ids(table: str) -> list[dict]:
    return [{"id": r["id"]} for r in TABLES[table]]


@dataclass(frozen=True)
class Endpoint:
    key: str
    route: str
    handler: object
    probes: object
    fix: str
    write: bool = False


ENDPOINTS = (
    Endpoint("get_case", "GET /cases/{id}", get_case, lambda: _ids("cases"),
             "Load the case through the caller's county scope, not by id alone."),
    Endpoint("list_cases", "GET /cases", list_cases, lambda: [{}], ""),
    Endpoint("search_cases", "GET /cases/search?q=", search_cases, lambda: [{"q": "synthetic"}],
             "Apply the county filter before the text match."),
    Endpoint("case_documents", "GET /cases/{id}/documents", case_documents, lambda: _ids("cases"),
             "Check the parent case belongs to the caller's county, not only that it exists."),
    Endpoint("get_document", "GET /documents/{id}", get_document, lambda: _ids("documents"),
             "A child record needs the same scope check as its parent case."),
    Endpoint("case_notes", "GET /cases/{id}/notes", case_notes, lambda: _ids("cases"), ""),
    Endpoint("get_family", "GET /families/{id}", get_family, lambda: _ids("families"), ""),
    Endpoint("export_placements", "GET /reports/placements.csv?county=", export_placements,
             lambda: [{"county": c} for c in COUNTIES],
             "Take the county from the session, never from the query string, and drop the raw query."),
    Endpoint("reassign_case", "POST /cases/{id}/reassign", reassign_case, lambda: _ids("cases"),
             "Check write permission on the target case before changing it.", write=True),
    Endpoint("state_review", "GET /state-review/cases/{id}", state_review, lambda: _ids("cases"), ""),
)
BY_KEY = {e.key: e for e in ENDPOINTS}
