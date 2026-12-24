"""Reads the two exports. Anything it does not understand is refused with its line number, not guessed."""
import csv
import io
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta

MAX_ROWS = 5000
MAX_CELL = 300


class InputError(ValueError):
    pass


@dataclass
class Row:
    """One line of the HR export. A rehired person has more than one."""
    n: int
    number: str
    first: str
    last: str
    email: str
    status: str
    type: str
    start: date | None
    end: date | None
    department: str
    location: str
    manager: str

    @property
    def name(self) -> str:
        return f"{self.first} {self.last}".strip()

    def works(self, day: date) -> bool:
        if self.start and self.start > day:
            return False
        if self.end:
            return self.end >= day
        return self.status != "terminated"

    def starts_later(self, day: date) -> bool:
        return bool(self.start and self.start > day)


@dataclass
class Account:
    email: str
    first: str
    last: str
    number: str
    active: bool
    seen: date | None
    created: date | None
    aliases: tuple[str, ...]
    department: str
    used_by: str

    @property
    def name(self) -> str:
        return f"{self.first} {self.last}".strip() or self.email

    def in_use(self, day: date) -> bool:
        # No sign-in date means nobody can say it is unused, so it is asked about.
        return self.seen is None or self.seen >= day - timedelta(days=30)


HR_FIELDS = {
    "number": ("Employee ID", True, ("employeeid", "employeenumber", "workerid", "employeeno", "id")),
    "first": ("First Name", True, ("firstname", "preferredfirstname", "givenname", "legalfirstname")),
    "last": ("Last Name", True, ("lastname", "preferredlastname", "familyname", "surname", "legallastname")),
    "email": ("Work Email", True, ("workemail", "email", "emailaddress", "primaryworkemail")),
    "status": ("Worker Status", True, ("workerstatus", "status", "employmentstatus")),
    "type": ("Worker Type", False, ("workertype", "type", "employmenttype")),
    "start": ("Start Date", False, ("startdate", "hiredate")),
    "end": ("Last Day", False, ("lastday", "enddate", "terminationdate", "contractenddate", "lastdayofwork")),
    "department": ("Department", False, ("department", "team", "costcenter")),
    "location": ("Location", False, ("location", "office", "site")),
    "manager": ("Manager", False, ("manager", "managername", "supervisor")),
}
DIR_FIELDS = {
    "email": ("Email", True, ("email", "username", "primaryemail", "emailaddress", "useremail")),
    "first": ("First Name", True, ("firstname", "givenname")),
    "last": ("Last Name", True, ("lastname", "familyname", "surname")),
    "number": ("Employee ID", False, ("employeeid", "employeenumber", "employeeidentifier")),
    "active": ("State", True, ("state", "status", "accountstatus")),
    "seen": ("Last Sign-in", False, ("lastsignin", "lastlogin", "lastsignintime", "lastactivity")),
    "created": ("Created", False, ("created", "creationtime", "createddate", "creationdate")),
    "aliases": ("Aliases", False, ("aliases", "alias", "emailaliases")),
    "department": ("Department", False, ("department", "orgunit", "team")),
    "used_by": ("Used By", False, ("usedby", "dependson", "runs", "notes")),
}
STATUSES = {"active": "active", "onleave": "on leave", "leave": "on leave", "leaveofabsence": "on leave",
            "terminated": "terminated", "inactive": "terminated", "left": "terminated"}
STATES = {"active": True, "activated": True, "enabled": True, "true": True, "staged": False,
          "suspended": False, "disabled": False, "inactive": False, "deactivated": False, "false": False}
EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[^@\s,;<>\"]+")


def squash(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def fold(text: str) -> str:
    """A name without accents, case and punctuation, so that Zoë Müller and ZOE MULLER compare equal."""
    text = text.replace("ß", "ss").replace("ø", "o").replace("Ø", "O").replace("ł", "l").replace("Ł", "L")
    text = unicodedata.normalize("NFKD", text)
    # Letters of any script stay; only marks and punctuation go.
    return "".join(c for c in text.lower() if c.isalnum())


def read_date(text: str) -> date | None:
    text = text.strip()
    if not text:
        return None
    try:
        if m := re.match(r"\d{4}-\d{2}-\d{2}(?=$|[T ])", text):
            return date.fromisoformat(m[0])
        month, day, year = text.split("/")
        return date(int(year), int(month), int(day))
    except ValueError:
        raise InputError(f"date '{text[:30]}' is not readable. Use 2026-12-07 or 12/7/2026") from None


def table(text: str, fields: dict, label: str, longest: int = MAX_CELL) -> list[tuple[int, dict]]:
    text = text.lstrip("\ufeff")
    if not text.strip():
        raise InputError(f"{label}: the file is empty")
    head = text.strip().splitlines()[0]
    mark = max(",;\t", key=head.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=mark)
    out, columns = [], None
    try:
        for cells in reader:
            if not any(c.strip() for c in cells):
                continue
            if columns is None:
                names = [squash(c) for c in cells]
                columns = {}
                for key, (title, needed, others) in fields.items():
                    at = next((names.index(o) for o in others if o in names), None)
                    if at is None and needed:
                        raise InputError(f"{label}: no column '{title}' in the first line")
                    columns[key] = at
                continue
            if any(len(c) > longest for c in cells):
                raise InputError(f"{label}, line {reader.line_num}: a cell is longer than {longest} characters")
            out.append((reader.line_num, {k: cells[i].strip() if i is not None and i < len(cells) else ""
                                          for k, i in columns.items()}))
            if len(out) > MAX_ROWS:
                raise InputError(f"{label}: more than {MAX_ROWS} rows")
    except csv.Error as e:
        raise InputError(f"{label}, line {reader.line_num}: {e}") from None
    if not out:
        raise InputError(f"{label}: no rows under the first line")
    return out


def collect(rows, make, label):
    out, bad = [], []
    for line, cells in rows:
        try:
            out.append(make(line, cells))
        except InputError as e:
            bad.append(f"{label}, line {line}: {e}")
    if bad:
        more = f" ... and {len(bad) - 5} more lines" if len(bad) > 5 else ""
        raise InputError("; ".join(bad[:5]) + more)
    return out


def hr(text: str) -> list[Row]:
    def make(line, c):
        if not c["number"]:
            raise InputError("no Employee ID")
        if not (c["first"] or c["last"]):
            raise InputError("no name")
        status = STATUSES.get(squash(c["status"]))
        if not status:
            raise InputError(f"status '{c['status'][:30]}' is not known. Use Active, On leave or Terminated")
        if c["email"] and not EMAIL.fullmatch(c["email"]):
            raise InputError(f"'{c['email'][:40]}' is not an email address")
        return Row(line, c["number"], c["first"], c["last"], c["email"].lower(), status, c["type"] or "Employee",
                   read_date(c["start"]), read_date(c["end"]), c["department"], c["location"], c["manager"])
    return collect(table(text, HR_FIELDS, "HR export"), make, "HR export")


def directory(text: str) -> list[Account]:
    seen = {}

    def make(line, c):
        email = c["email"].lower()
        if not EMAIL.fullmatch(email):
            raise InputError(f"'{email[:40]}' is not an email address")
        if email in seen:
            raise InputError(f"{email} is already in line {seen[email]}")
        seen[email] = line
        state = STATES.get(squash(c["active"]))
        if state is None:
            raise InputError(f"state '{c['active'][:30]}' is not known. Use active or suspended")
        aliases = tuple(a.lower() for a in re.split(r"[;,\s|]+", c["aliases"]) if a)
        return Account(email, c["first"], c["last"], c["number"], state, read_date(c["seen"]), read_date(c["created"]),
                       aliases, c["department"], c["used_by"])
    return collect(table(text, DIR_FIELDS, "Directory export"), make, "Directory export")


def write_directory(accounts: list[Account]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow([title for title, _, _ in DIR_FIELDS.values()])
    for a in accounts:
        w.writerow([a.email, a.first, a.last, a.number, "active" if a.active else "suspended", a.seen or "",
                    a.created or "", ";".join(a.aliases), a.department, a.used_by])
    return out.getvalue()


def write_hr(rows: list[Row]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow([title for title, _, _ in HR_FIELDS.values()])
    for r in rows:
        w.writerow([r.number, r.first, r.last, r.email, r.status.capitalize(), r.type, r.start or "", r.end or "",
                    r.department, r.location, r.manager])
    return out.getvalue()
