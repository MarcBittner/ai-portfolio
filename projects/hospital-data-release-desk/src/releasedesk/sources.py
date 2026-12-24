"""Reads what the reader hands over: the agreement, its term sheet, the manifest and the files."""

import csv
import hashlib
import io
import re
from dataclasses import dataclass, field
from datetime import date

import yaml

KEYS = ("mrn", "subject_id")
FILES = {
    "patients": ["birth_date", "sex", "zip"],
    "diagnoses": ["icd10", "diagnosis_date"],
    "treatments": ["drug", "start_date"],
    "labs": ["test_code", "value", "unit", "collected_date"],
    "notes": ["note_id", "note_type", "department", "note_date", "text"],
}
DATE_COLUMN = {"diagnoses": "diagnosis_date", "treatments": "start_date", "labs": "collected_date",
               "notes": "note_date"}
MAX_ROWS = 2000


class InputError(Exception):
    def __init__(self, where: str, message: str):
        super().__init__(f"{where}: {message}")
        self.where, self.message = where, message


@dataclass
class Table:
    name: str
    columns: list[str]
    rows: list[dict]
    key: str
    broken: int = 0
    received: int = 0


@dataclass
class Term:
    clause: str
    value: object
    landing_only: list[str] = field(default_factory=list)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def count_rows(text: str) -> int:
    try:
        return max(sum(1 for row in csv.reader(io.StringIO(text)) if row) - 1, 0)
    except csv.Error:
        return -1


def read_table(name: str, text: str) -> Table:
    where = f"{name}.csv"
    if "\x00" in text:
        raise InputError(where, "this is not a text file")
    try:
        lines = [r for r in csv.reader(io.StringIO(text.lstrip("\ufeff"))) if any(c.strip() for c in r)]
    except csv.Error as e:
        raise InputError(where, f"cannot be read as CSV ({e})") from e
    if not lines:
        raise InputError(where, "is empty; it needs a header line")
    columns = [c.strip().lower() for c in lines[0]]
    if len(set(columns)) != len(columns):
        raise InputError(where, "has two columns with the same name")
    key = next((k for k in KEYS if k in columns), None)
    if key is None:
        raise InputError(where, "has no mrn or subject_id column, so its rows belong to nobody")
    if len(lines) - 1 > MAX_ROWS:
        raise InputError(where, f"has more than {MAX_ROWS} rows; this demo stops there")
    good = [r for r in lines[1:] if len(r) == len(columns)]
    rows = [dict(zip(columns, (c.strip() for c in r), strict=True)) for r in good]
    return Table(name, columns, rows, key, len(lines) - 1 - len(good), len(lines) - 1)


def read_date(text: str) -> date | None:
    iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text)
    us = None if iso else re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if not iso and not us:
        return None
    year, month, day = (iso[1], iso[2], iso[3]) if iso else (us[3], us[1], us[2])
    try:
        return date(int(year), int(month), int(day))
    except ValueError:
        return None


class _Loader(yaml.SafeLoader):
    """A few aliases can unfold into gigabytes, and a term sheet has no use for them."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise yaml.YAMLError("aliases (*name) are not accepted")
        return super().compose_node(parent, index)


def read_yaml(where: str, text: str) -> dict:
    try:
        data = yaml.load(text, _Loader)
    except (yaml.YAMLError, ValueError, RecursionError) as e:
        mark = getattr(e, "problem_mark", None)
        raise InputError(where, "is not valid YAML" + (f" near line {mark.line + 1}" if mark else "")) from e
    if not isinstance(data, dict):
        raise InputError(where, "must be a list of named entries, such as `name: value`")
    return data


CHOICES = {
    "release_level": ("limited_data_set", "deidentified"),
    "deidentified_by": ("landing_zone", "hospital"),
    "dates": ("shifted", "actual"),
    "day_offsets": ("allowed",),
    "encryption": ("customer_managed_key",),
    "local_copies": ("forbidden",),
}
NUMBERS = ("raw_retention_days", "access_log_days", "min_cell")
LISTS = ("note_types", "part2_departments", "regions")


def _strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def read_terms(text: str) -> dict[str, Term]:
    where, terms = "terms.yaml", {}
    for name, entry in read_yaml(where, text).items():
        if name not in CHOICES and name not in NUMBERS and name not in LISTS and name != "fields":
            raise InputError(where, f"`{name}` is not a term this desk knows")
        if not isinstance(entry, dict) or "clause" not in entry or "value" not in entry:
            raise InputError(where, f"`{name}` needs a clause and a value")
        value, landing = entry["value"], entry.get("landing_only") or []
        if name in CHOICES and value not in CHOICES[name]:
            raise InputError(where, f"`{name}` must be one of: {', '.join(CHOICES[name])}")
        if name in NUMBERS and (type(value) is not int or not 1 <= value <= 36500):
            raise InputError(where, f"`{name}` must be a whole number above 0")
        if name in LISTS and not _strings(value):
            raise InputError(where, f"`{name}` must be a list of words")
        if name == "fields" and not (isinstance(value, dict) and set(value) <= set(FILES) and _strings(landing)
                                     and all(_strings(v) for v in value.values())):
            raise InputError(where, "`fields` must list columns for " + ", ".join(FILES))
        terms[name] = Term(str(entry["clause"]), value, landing)
    return terms


def read_clauses(text: str) -> dict[str, str]:
    clauses, current = {}, None
    for line in text.splitlines():
        start = re.match(r"^\W*(\d+\.\d+)\W*\s+(.*)$", line)
        if start:
            current = start[1]
            clauses[current] = start[2].strip()
        elif not line.strip() or line.startswith("#"):
            current = None
        elif current:
            clauses[current] += " " + line.strip()
    return clauses


NEEDLES = {
    "limited_data_set": "limited data set", "deidentified": "de-identified", "landing_zone": "landing zone",
    "hospital": "by the hospital", "shifted": "shifted", "actual": "actual", "allowed": "elapsed days",
    "customer_managed_key": "customer-managed", "forbidden": "local device",
}


# Words that show a clause sets a limit. A term left out of the sheet must not quietly become our own standard.
TOPICS = {
    "raw_retention_days": r"\bdelet|\bdestr", "access_log_days": r"\blogs?\b", "regions": r"\bregions?\b",
    "min_cell": r"\b(?:fewer|smaller|less) than\b", "note_types": r"\bnotes?\b", "part2_departments": r"\bpart 2\b",
}


def forgotten(terms: dict[str, Term], clauses: dict[str, str]) -> list[str]:
    cited = {t.clause for t in terms.values()}
    return [f"clause {number} sets {name}, but the term sheet leaves it out" for name, words in TOPICS.items()
            if name not in terms for number, clause in clauses.items()
            if number not in cited and re.search(words, clause, re.IGNORECASE)]


def sheet_errors(terms: dict[str, Term], clauses: dict[str, str]) -> list[str]:
    """A term sheet is typed by a person. Each value has to be readable in the clause it cites."""
    errors = []
    for name, term in terms.items():
        clause = clauses.get(term.clause)
        if clause is None:
            errors.append(f"{name} cites clause {term.clause}, which is not in the agreement")
            continue
        low = clause.lower()
        if name in NUMBERS:
            missing = [] if re.search(rf"(?<!\d){term.value}(?!\d)", clause) else [str(term.value)]
        elif name == "fields":
            wanted = [c for cols in term.value.values() for c in cols] + term.landing_only
            missing = [c for c in dict.fromkeys(wanted) if not re.search(rf"\b{re.escape(c.lower())}\b", low)]
        elif name in LISTS:
            missing = [v for v in term.value if v.lower() not in low]
        else:
            missing = [] if NEEDLES[term.value] in low else [str(term.value).replace("_", " ")]
        if missing:
            errors.append(f"{name} says {', '.join(missing)}, but clause {term.clause} does not")
    return errors + forgotten(terms, clauses)
