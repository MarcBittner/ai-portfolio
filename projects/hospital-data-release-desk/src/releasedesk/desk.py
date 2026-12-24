"""One question: may this hospital's delivery go into the research environment, and if not, what is the fastest
honest way there that still answers the study?"""

import hashlib
import hmac
import json
import math
import os
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from difflib import unified_diff
from itertools import product

import yaml

from . import deid, feasibility, terraform
from .feasibility import Study
from .sources import (
    DATE_COLUMN,
    InputError,
    Table,
    Term,
    count_rows,
    read_clauses,
    read_date,
    read_table,
    read_terms,
    read_yaml,
    sha,
    sheet_errors,
)

# Used where the agreement says nothing about our own systems. Silence about the hospital's data is never filled in.
HOUSE = {"regions": ["us-east-1", "us-east-2", "us-west-1", "us-west-2"], "raw_retention_days": 30,
         "access_log_days": 365, "min_cell": 11}
LEAD = {"legal_days": 30, "privacy_days": 5, "hospital_days": 5}
DIRECT = {"mrn", "first_name", "last_name", "name", "phone", "email", "ssn", "address", "street", "fax",
          "health_plan_id", "account_number"}
THERAPY = "psychotherapy"
# Three-digit ZIP areas with 20,000 people or fewer, as listed in the federal de-identification guidance.
SMALL_ZIP3 = {"036", "059", "063", "102", "203", "556", "692", "790", "821", "823", "830", "831", "878", "879", "884", "890", "893"}
HGB_CODES = {"HGB", "HB", "718-7"}
LINK_KEY = os.environ.get("LINK_KEY", "demo-link-key").encode()


def write_manifest(files: dict[str, str], dates: str = "actual") -> str:
    listed = {f"{n}.csv": {"rows": count_rows(t), "sha256": sha(t)} for n, t in files.items() if t.strip()}
    return yaml.safe_dump({"dates": dates, "files": listed}, sort_keys=False)


@dataclass
class Treated:
    tables: dict[str, list[dict]]
    held: Counter
    mode: str
    count_tables: dict[str, list[dict]]
    survivors: list[dict] = field(default_factory=list)
    pairs: list[dict] = field(default_factory=list)
    cleaned_notes: int = 0
    sent: set[str] = field(default_factory=set)


def _code(kind: str, value: str) -> str:
    return hmac.new(LINK_KEY, f"{kind}:{value}".encode(), hashlib.sha256).hexdigest()[:16]


def _shift(key: str) -> int:
    """Between half a year back and half a year forward, never zero, the same in every delivery."""
    n = int(_code("shift", key), 16) % 364 - 182
    return n if n < 0 else n + 1


def _lab(row: dict) -> tuple[str, float | None, str, str]:
    """(code, value, unit, verdict) where the verdict is fine, suspect or unusable."""
    code, unit = row.get("test_code", ""), row.get("unit", "")
    try:
        value = float(row.get("value", ""))
    except ValueError:
        return code, None, unit, "unusable"
    if not math.isfinite(value):
        return code, None, unit, "unusable"
    if code.upper() not in HGB_CODES:
        return code, value, unit, "fine"
    flat = unit.lower().replace(" ", "")
    if flat == "g/dl" and 3 <= value <= 25:
        return "HGB", value, "g/dL", "fine"
    if flat == "g/l" and 30 <= value <= 250:
        return "HGB", round(value / 10, 2), "g/dL", "fine"
    if 30 <= value <= 250 and flat in ("g/dl", ""):
        return "HGB", round(value / 10, 2), "g/dL", "suspect"
    return "HGB", None, unit, "unusable"


def _rows(n: int) -> str:
    return f"{n} row" if n == 1 else f"{n} rows"


class Desk:
    def __init__(self, ws: dict, study: dict | None = None):
        self.ws, self.study = ws, Study.read(study or {})
        self.terms = read_terms(ws["terms"])
        self.clauses = read_clauses(ws["agreement"])
        self.tables: dict[str, Table] = {n: read_table(n, t) for n, t in ws["files"].items()
                                         if t.strip() or n == "patients"}
        self.manifest = read_yaml("manifest.yaml", ws["manifest"])
        if not isinstance(self.manifest.get("files"), dict):
            raise InputError("manifest.yaml", "needs `files` with rows and sha256 for each file")
        self.infra_rules = {k: self.terms[k].value if k in self.terms else v for k, v in HOUSE.items()}
        self.infra = terraform.check(ws["terraform"], self.infra_rules)
        self._people()
        self.notes = self.tables["notes"].rows if "notes" in self.tables else []
        self.units = Counter(_lab(r)[3] for r in self.tables["labs"].rows) if "labs" in self.tables else Counter()
        self._treated: dict = {}
        self._parts: dict = {}
        self._counted: dict = {}

    def _people(self):
        table, seen = self.tables["patients"], {}
        self.shared_keys, program = set(), set()
        for row in table.rows:
            key = row[table.key]
            if key in seen and seen[key] != row:
                self.shared_keys.add(key)
            seen.setdefault(key, row)
            if self._part2(row):
                program.add(key)
        self.people = {k: deid.Person(k, r.get("first_name", ""), r.get("last_name", ""),
                                      read_date(r.get("birth_date", "")))
                       for k, r in seen.items() if k and k not in self.shared_keys | program}
        self.patient_rows = {k: r for k, r in seen.items() if k in self.people}
        self.codes = {k: _code("patient", k) for k in self.people}
        self.shifts = {k: _shift(k) for k in self.people}
        self.roster = deid.Roster([deid.Person(k, r.get("first_name", ""), r.get("last_name", ""))
                                   for k, r in seen.items() if k])

    # What the signed terms allow, after the changes a plan assumes.

    def value(self, name, default=None):
        return self.terms[name].value if name in self.terms else default

    @property
    def level(self):
        return self.value("release_level", "deidentified")

    def mode(self, choices) -> str:
        if self.level == "limited_data_set" or choices["dates"] == "amend":
            return self.value("dates", "shifted") if self.level == "limited_data_set" else "shifted"
        return {"offsets": "offset"}.get(choices["dates"], "year")

    def note_types(self) -> list[str] | None:
        return self.value("note_types")

    def _part2(self, row) -> bool:
        return row.get("department", "").lower() in {d.lower() for d in self.value("part2_departments", [])}

    def _excluded(self, note) -> bool:
        return note.get("note_type", "").lower() == THERAPY or self._part2(note)

    def _covered(self, note) -> bool:
        allowed = self.note_types()
        return allowed is None or note.get("note_type", "").lower() in {t.lower() for t in allowed}

    def permitted(self, name) -> list[str]:
        fields = self.value("fields", {}).get(name, [])
        if not fields and name == "notes" and self.note_types() is None:
            fields = ["note_id", "note_type", "note_date", "text"]
        landing = set(self.terms["fields"].landing_only) if "fields" in self.terms else set()
        return [c for c in fields if c not in landing and c not in DIRECT]

    # Treatment: what the landing zone does before anything is handed over.

    def treated(self, choices, decisions=None) -> Treated:
        key = (tuple(sorted(choices.items())), tuple(sorted((decisions or {}).items())))
        if key not in self._treated:
            self._treated[key] = self._treat(choices, decisions or {})
        return self._treated[key]

    def _anchors(self) -> dict[str, date]:
        """First day of the diagnosis the study asks for; without one, of any diagnosis."""
        table, first = self.tables.get("diagnoses"), {}
        prefix = self.study.icd_prefix.replace(".", "")
        for row in table.rows if table else []:
            day = read_date(row.get("diagnosis_date", ""))
            if day:
                rank = (not row.get("icd10", "").replace(".", "").startswith(prefix), day)
                first[row[table.key]] = min(first.get(row[table.key], rank), rank)
        return {k: rank[1] for k, rank in first.items()}

    def _treat(self, choices, decisions) -> Treated:
        mode, anchors = self.mode(choices), self._anchors()
        harbor = mode in ("year", "offset")
        out = Treated({}, Counter(), mode, {"patients": []}, sent=set(self.tables))
        patients, allowed = [], set(self.permitted("patients"))
        for key, person in self.people.items():
            row, anchor = self.patient_rows[key], anchors.get(key)
            age = None
            if person.born and anchor and "birth_date" in allowed:
                age = anchor.year - person.born.year - ((anchor.month, anchor.day) < (person.born.month,
                                                                                    person.born.day))
            new = {"subject": self.codes[key]}
            if "birth_date" in allowed:
                if harbor:
                    # A birth year that gives away an age over 89 has to go as well.
                    old = person.born is not None and date.today().year - person.born.year > 89
                    new |= {"birth_year": person.born.year if person.born and not old else None, "age_over_89": old}
                    age = min(age, 90) if age is not None else None
                else:
                    new["birth_date"] = self._moved(person.born, mode, key, anchor)
                if mode != "year":
                    new["age_at_diagnosis"] = age
            if "zip" in allowed and "zip" in row:
                zip3 = row["zip"][:3]
                new["zip"] = row["zip"] if not harbor else "000" if zip3 in SMALL_ZIP3 or len(zip3) < 3 else zip3
            for column in allowed - {"birth_date", "zip"}:
                if column in row:
                    new[column] = row[column]
            patients.append(new)
        out.tables["patients"] = patients
        out.held["patients"] = self.tables["patients"].received - len(patients)
        out.count_tables["patients"] = [{"birth_year": p.get("birth_year"), **p} for p in patients]
        for name in ("diagnoses", "treatments", "labs"):
            if name in self.tables:
                units = choices["units"] if name == "labs" else None
                part = self._once((name, mode, units), lambda n=name: self._treat_events(n, mode, anchors, choices))
                out.tables[name], out.count_tables[name] = part
                out.held[name] = self.tables[name].received - len(part[0])
        if "notes" in self.tables:
            part = self._once(("notes", mode, choices["notes"], tuple(sorted(decisions.items()))),
                              lambda: self._treat_notes(mode, anchors, choices, decisions))
            out.tables["notes"], out.count_tables["ecog_readings"], out.survivors, out.cleaned_notes, out.pairs = part
            out.held["notes"] = self.tables["notes"].received - len(part[0])
        return out

    def _once(self, key, work):
        """Plans differ in one choice at a time, so most tables come out the same and are treated once."""
        if key not in self._parts:
            self._parts[key] = work()
        return self._parts[key]

    def _moved(self, day, mode, key, anchor):
        if day is None:
            return None
        if mode == "year":
            return day.year
        if mode == "offset":
            return (day - anchor).days if anchor else None
        if mode == "shifted":
            try:
                return (day + timedelta(days=self.shifts[key])).isoformat()
            except OverflowError:
                return None
        return day.isoformat()

    def _dated(self, name, day, mode, key, anchor) -> tuple[dict, dict]:
        """The released date column under its new name, and the same value for the counting tables."""
        stem, moved = DATE_COLUMN[name].removesuffix("_date"), self._moved(day, mode, key, anchor)
        if mode == "year":
            return {f"{stem}_year": moved}, {"yr": moved}
        if mode == "offset":
            return {f"{stem}_day": moved}, {"pos": moved}
        return {f"{stem}_date": moved}, {"pos": moved}

    def _treat_events(self, name, mode, anchors, choices) -> tuple[list[dict], list[dict]]:
        table, allowed, column = self.tables[name], self.permitted(name), DATE_COLUMN[name]
        rows, counted, seen = [], [], set()
        for row in table.rows:
            key, day = row[table.key], read_date(row.get(column, ""))
            same = tuple(row.values())
            if key not in self.people or self._part2(row) or (column in table.columns and day is None) or same in seen:
                continue
            seen.add(same)
            row = dict(row)
            if name == "labs":
                code, value, unit, verdict = _lab(row)
                if verdict == "unusable" or (verdict == "suspect" and choices["units"] == "leave_out"):
                    continue
                row |= {"test_code": code, "value": value, "unit": unit}
            anchor = anchors.get(key)
            dated, position = self._dated(name, day, mode, key, anchor) if column in allowed else ({}, {})
            subject = {"subject": self.codes[key]}
            kept = {c: row[c] for c in allowed if c in row and c != column}
            rows.append(subject | kept | dated)
            counted.append(subject | kept | position)
        return rows, counted

    def _treat_notes(self, mode, anchors, choices, decisions) -> tuple[list[dict], list[dict], list[dict], int, list[dict]]:
        table, allowed = self.tables["notes"], self.permitted("notes")
        rows, readings, survivors, cleaned, pairs = [], [], [], 0, []
        for row in table.rows if choices["notes"] == "include" else []:
            key, day = row[table.key], read_date(row.get("note_date", ""))
            ref = row.get("note_id", "")
            if (key not in self.people or day is None or self._excluded(row) or not self._covered(row)
                    or decisions.get(ref) == "quarantine" or "text" not in allowed):
                continue
            person, anchor = self.people[key], anchors.get(key)
            rule = deid.DateRule(mode, self.shifts[key], anchor)
            text = deid.redact(row.get("text", ""), person, self.roster, rule)
            cleaned += text != row.get("text", "")
            hits = deid.second_look(text, person, self.roster, mode)
            if hits and decisions.get(ref) == "mask":
                text = deid.mask(text, hits)
                hits = deid.second_look(text, person, self.roster, mode)
            if hits:
                survivors.append({"note": ref, "type": row.get("note_type", ""), "text": deid.shade(text, hits),
                                  "found": [{"seen": h.seen, "why": h.why} for h in hits]})
            pairs.append({"note": ref, "sent": row.get("text", ""), "cleaned": text})
            dated, position = self._dated("notes", day, mode, key, anchor)
            subject = {"subject": self.codes[key]}
            new = subject | {"note_id": _code("note", ref), "note_type": row.get("note_type", ""), "text": text}
            rows.append({c: v for c, v in new.items() if c == "subject" or c in allowed}
                        | (dated if "note_date" in allowed else {}))
            written, score = deid.read_ecog(text)
            if written:
                readings.append(subject | {"score": score} | position)
        return rows, readings, survivors, cleaned, pairs

    def counted(self, choices, decisions=None) -> dict:
        key = (tuple(sorted(choices.items())), tuple(sorted((decisions or {}).items())))
        if key not in self._counted:
            t = self.treated(choices, decisions)
            self._counted[key] = feasibility.run(t.count_tables, self.study, t.mode, t.sent)
        return self._counted[key]

    # Findings: what was signed, what is there, what closes the gap.

    def options(self) -> dict[str, list[dict]]:
        dims = {}
        if self.level == "deidentified":
            signed = "day_offsets" in self.terms
            dims["dates"] = [
                {"id": "year", "label": "Keep only the year"},
                {"id": "offsets", "label": "Replace dates with days since diagnosis"
                 + ("" if signed else ", after a side letter")},
                {"id": "amend", "label": "Amend the agreement to a limited data set with shifted dates"}]
        if self.notes:
            silent = self.note_types() is None
            dims["notes"] = [{"id": "include", "label": "Amend the agreement to cover notes" if silent
                              else "Clean the notes and release them"},
                             {"id": "leave_out", "label": "Leave the notes in the landing zone"}]
        if self.units["suspect"]:
            dims["units"] = [{"id": "convert", "label": "Read the mislabelled results as g/L and convert"},
                             {"id": "leave_out", "label": "Leave the mislabelled results out"}]
        return dims

    def findings(self, choices) -> list[dict]:
        rows = []

        def add(name, title, state, found, where, action="", kind=None, term=None, days=0, it="", privacy=""):
            cited = self.terms.get(term) if term else None
            rows.append({"id": name, "title": title, "state": state, "found": found, "where": where,
                         "action": action, "kind": kind, "days": days, "it": it, "privacy": privacy,
                         "clause": cited.clause if cited else None,
                         "signed": self.clauses.get(cited.clause, "") if cited else None})

        self._sheet_finding(add)
        self._transfer_finding(add)
        self._column_findings(add)
        self._date_finding(add, choices)
        self._note_findings(add, choices)
        self._program_finding(add, choices)
        self._row_findings(add, choices)
        titles = {"region": ("Data stays in the agreed region", "regions"),
                  "encryption": ("Raw files use a key of our own", "encryption"),
                  "retention": ("Raw files are deleted on time", "raw_retention_days"),
                  "access_log": ("Every access is recorded long enough", "access_log_days"),
                  "local_copies": ("Nothing reaches a local device", "local_copies"),
                  "public_access": ("The landing bucket is private", None)}
        for name, (title, term) in titles.items():
            got = self.infra[name]
            if got.ok:
                add(name, title, "met", got.found, f"main.tf, {got.where}", term=term)
            elif got.ok is False and name in terraform.FIXABLE:
                add(name, title, "open", got.found, f"main.tf, {got.where}", "Change main.tf. The edit is written for you at the top of the page.",
                    "terraform", term)
            else:
                add(name, title, "open", got.found, f"main.tf, {got.where}",
                    "Edit main.tf by hand under Source files.", "edit", term)
        rank = {"open": 0, "treated": 1, "met": 2}
        return sorted(rows, key=lambda r: rank[r["state"]])

    def _sheet_finding(self, add):
        errors = sheet_errors(self.terms, self.clauses)
        errors += [f"{n} is missing" for n in ("release_level", "deidentified_by", "fields") if n not in self.terms]
        if errors:
            add("sheet", "The term sheet says what was signed", "open", "; ".join(errors) + ".", "terms.yaml",
                "Correct the term sheet under Source files. The agreement text wins.", "edit")
        else:
            add("sheet", "The term sheet says what was signed", "met",
                f"All {len(self.terms)} terms can be read in the clause they cite.", "terms.yaml")

    def _transfer_finding(self, add):
        wrong, listed = [], self.manifest["files"]
        for name, text in self.ws["files"].items():
            if not text.strip():
                continue
            entry = listed.get(f"{name}.csv")
            if not isinstance(entry, dict):
                wrong.append(f"{name}.csv is not in the manifest")
            elif entry.get("rows") != count_rows(text):
                wrong.append(f"{name}.csv: {entry.get('rows')} rows announced, {count_rows(text)} arrived")
            elif entry.get("sha256") != sha(text):
                wrong.append(f"{name}.csv does not match its checksum")
        wrong += [f"{n} was announced but did not arrive" for n in listed
                  if not str(self.ws["files"].get(str(n).removesuffix(".csv"), "")).strip()]
        if wrong:
            add("transfer", "The files arrived whole", "open", "; ".join(wrong) + ".", "manifest.yaml",
                "Ask the hospital to send the file again. A cut-off file cannot be repaired here.", "resend",
                days="hospital_days", it=f"Please send the delivery again: {'; '.join(wrong)}.")
        else:
            add("transfer", "The files arrived whole", "met", "Row counts and checksums match the manifest.",
                "manifest.yaml")

    def cut_short(self) -> bool:
        """True when a file is shorter than announced, so any count on it is too low."""
        listed = self.manifest["files"]
        return any(isinstance(e := listed.get(f"{n}.csv"), dict) and isinstance(e.get("rows"), int)
                   and count_rows(t) < e["rows"] for n, t in self.ws["files"].items())

    def _column_findings(self, add):
        landing = set(self.terms["fields"].landing_only) if "fields" in self.terms else set()
        by_hospital = self.value("deidentified_by") == "hospital"
        extra, direct, missing = [], [], []
        for name, table in self.tables.items():
            wanted = self.permitted(name)
            for column in table.columns:
                if by_hospital and column in DIRECT:
                    direct.append(f"{column} in {name}.csv")
                elif column not in wanted and column not in landing and column != table.key:
                    extra.append(f"{column} in {name}.csv")
        for name, columns in self.value("fields", {}).items():
            have = self.tables[name].columns if name in self.tables else []
            missing += [f"{c} in {name}.csv" for c in columns if c not in have]
        title = "Only agreed fields arrive"
        if direct:
            add("columns", title, "open", f"{', '.join(direct)}. The hospital had to remove this before sending.",
                "column names", "Do not just drop it. Tell the privacy officer, delete the file, ask for a new one.",
                "resend", "deidentified_by", "hospital_days",
                it=f"Please send a new file without {', '.join(direct)}. The agreement says you remove this first.",
                privacy=f"We received columns that had to be removed before transfer: {', '.join(direct)}.")
        elif extra:
            add("columns", title, "treated", f"Not agreed: {', '.join(extra)}.", "column names",
                "The column is dropped at release, and the hospital is asked to stop sending it.", "landing", "fields",
                it=f"Please stop sending these columns: {', '.join(extra)}. The agreement does not list them.",
                privacy=f"We received columns the agreement does not list: {', '.join(extra)}.")
        else:
            add("columns", title, "met", "Every column is on the agreed list.", "column names", term="fields")
        if missing:
            add("missing", "Every agreed field arrives", "treated", f"Not sent: {', '.join(missing)}.", "column names",
                "Released without it. Criteria that need it answer \"cannot tell\". The hospital is asked for it.",
                "landing", "fields", it=f"Please add the agreed fields that did not arrive: {', '.join(missing)}.")

    def _date_finding(self, add, choices):
        title, sent = "Dates leave the way it was signed", str(self.manifest.get("dates", "actual"))
        where = "manifest.yaml, dates"
        if self.level == "limited_data_set":
            if self.value("dates", "shifted") == "actual":
                add("dates", title, "met", f"The files arrive with {sent} dates. Real dates may be used.", where, term="dates")
            else:
                add("dates", title, "treated", f"The files arrive with {sent} dates.", where,
                    "Every date of a patient moves by the same hidden number of days, in tables and in notes. "
                    "Intervals stay exact.", "landing", "dates")
            return
        found = f"The files arrive with {sent} dates. De-identified data may keep only the year."
        if choices["dates"] == "year":
            add("dates", title, "treated", found, where, "Every date is cut down to its year. Intervals are lost.",
                "landing", "release_level")
        elif choices["dates"] == "offsets" and "day_offsets" in self.terms:
            add("dates", title, "treated", found, where,
                "Dates become days since diagnosis. No calendar date is left, intervals stay exact.", "landing",
                "day_offsets")
        elif choices["dates"] == "offsets":
            add("dates", title, "open", found, where, "The privacy officer confirms in a side letter that elapsed days "
                "may be released.", "paper", "release_level", "privacy_days")
        else:
            add("dates", title, "open", found, where, "Legal amends the agreement to a limited data set.", "paper",
                "release_level", "legal_days")

    def _note_findings(self, add, choices):
        if not self.notes:
            return
        covered = "Physician notes are covered"
        silent, include = self.note_types() is None, choices["notes"] == "include"
        if not include:
            reason = "The agreement says nothing about notes." if silent else "The agreement covers notes."
            add("note_permission", covered, "treated", f"{len(self.notes)} notes arrived. {reason}", "notes.csv",
                "All notes stay in the landing zone and are deleted there.", "landing", "note_types",
                privacy=f"We received {len(self.notes)} notes, and the agreement says nothing about notes." if silent else "")
            return
        if silent:
            add("note_permission", covered, "open",
                f"{len(self.notes)} notes arrived. The agreement says nothing about notes, and silence is not a yes.",
                "notes.csv", "Legal adds a clause that names the note types.", "paper", days="legal_days")
        else:
            other = Counter(n.get("note_type", "") for n in self.notes if not self._covered(n) and not self._excluded(n))
            if other:
                kinds = ", ".join(f"{n} {k or 'untyped'}" for k, n in other.most_common(5))
                add("note_permission", covered, "treated", f"Note types outside the agreement: {kinds}.",
                    "notes.csv, note_type", "They stay in the landing zone.", "landing", "note_types",
                    privacy=f"We received note types the agreement does not cover: {kinds}.")
            else:
                add("note_permission", covered, "met", "Every note type is on the agreed list.",
                    "notes.csv, note_type", term="note_types")
        t = self.treated(choices)
        clean = "No identifiers in note text"
        by_hospital = self.value("deidentified_by") == "hospital"
        tagged = sum(bool(re.search(r"\[(NAME|MRN|PHONE|EMAIL|SSN|ADDRESS)\]", n["text"])) for n in t.tables["notes"]
                     if "text" in n)
        names = "" if self.roster.pairs else " No name list came with the files, so names are only found by pattern."
        if by_hospital and tagged:
            add("note_text", clean, "open", f"{tagged} notes still name a person or a number the hospital had to remove.",
                "notes.csv, text", "Tell the privacy officer, delete the file, ask for a new one.", "resend",
                "deidentified_by", "hospital_days", it=f"Please send notes.csv again. {tagged} notes still name a person "
                "or a number. The agreement says you remove this first.",
                privacy=f"We received {tagged} notes that still name a person or a number.")
        elif t.cleaned_notes or t.survivors:
            add("note_text", clean, "treated", f"{t.cleaned_notes} of {len(t.tables['notes'])} notes hold names, record "
                f"numbers, contacts or dates.{names}", "notes.csv, text",
                "They are removed at release. A second, softer look then stops the release if something is left.",
                "landing", "deidentified_by")
        else:
            add("note_text", clean, "met", f"Nothing to remove was found.{names}", "notes.csv, text",
                term="deidentified_by")

    def _program_finding(self, add, choices):
        """Part 2 records come under a stricter law, in whichever file they arrive."""
        locked = "Therapy notes and Part 2 records stay out"
        notes = self.notes if choices["notes"] == "include" else []
        others = [t for n, t in self.tables.items() if n != "notes" and "department" in t.columns]
        if not notes and not others:
            return
        where = "note_type and department"
        if "part2_departments" not in self.terms:
            add("note_excluded", locked, "open", "Nobody has said which departments run a Part 2 substance use program.",
                where, "Ask the hospital for the list and add part2_departments to the term sheet.",
                "edit", days="hospital_days", it="Please tell us which departments run a Part 2 substance use program.")
            return
        therapy = sum(n.get("note_type", "").lower() == THERAPY for n in notes)
        program = sum(self._excluded(n) for n in notes) - therapy
        found = [f"{therapy} psychotherapy notes"] if therapy else []
        found += [f"{program} notes from a Part 2 program"] if program else []
        found += [f"{_rows(n)} in {t.name}.csv from a Part 2 program" for t in others
                  if (n := sum(self._part2(r) for r in t.rows))]
        if found:
            add("note_excluded", locked, "treated", f"Arrived: {', '.join(found)}.", where,
                "They stay in the landing zone. A message to the privacy officer is drafted.", "landing",
                "part2_departments", privacy=f"We received {', '.join(found)}.")
        else:
            add("note_excluded", locked, "met", "None arrived.", where, term="part2_departments")

    def _row_findings(self, add, choices):
        lost, stranger = Counter(), Counter()
        for name, table in self.tables.items():
            column = DATE_COLUMN.get(name)
            for row in table.rows:
                if row[table.key] not in self.people:
                    stranger[name] += 1
                elif column in table.columns and read_date(row.get(column, "")) is None:
                    lost[name] += 1
            lost[name] += table.broken
        lost["labs"] += self.units["unusable"]
        parts = [f"{k}.csv: {_rows(n)} that match no single patient" for k, n in stranger.items() if n]
        parts += [f"{k}.csv: {_rows(n)} with an unreadable date, value or length" for k, n in lost.items() if n]
        title = "Every row can be tied to a patient"
        if parts:
            add("rows", title, "treated", "; ".join(parts) + ".", "all files",
                "Held back. A note without a patient cannot be searched for that patient's name.", "landing",
                it=f"Please check these rows: {'; '.join(parts)}.")
        else:
            add("rows", title, "met", "All rows match the patient list and can be read.", "all files")
        if self.units["suspect"]:
            action = ("Converted from g/L to g/dL. The hospital is asked to confirm the feed."
                      if choices["units"] == "convert" else "Left out. The hospital is asked for the right unit.")
            add("units", "Lab units make sense", "treated",
                f"{self.units['suspect']} hemoglobin results sit between 30 and 250 without a g/L label. No living "
                "patient has that in g/dL. Read as sent, they would pass almost any minimum.",
                "labs.csv, value and unit", action, "landing",
                it=f"Please confirm the unit of {self.units['suspect']} hemoglobin results in labs.csv. They are not "
                "labelled g/L, but the values only fit g/L.")
        elif "labs" in self.tables:
            add("units", "Lab units make sense", "met", "Every hemoglobin result fits its unit.",
                "labs.csv, value and unit")

    # Plans: every combination of choices, with its time and what the study keeps.

    def days(self, findings, lead) -> int:
        own = sum({"terraform": 0.5, "edit": 0.5}.get(f["kind"], 0) for f in findings if f["state"] == "open")
        own += any(f["state"] == "treated" for f in findings)
        waits = [lead[f["days"]] for f in findings if f["state"] == "open" and f["days"]]
        return max([math.ceil(own), 1, *waits])

    def default_choices(self) -> dict:
        return {"dates": "year", "notes": "include", "units": "convert"}

    def plans(self, lead) -> list[dict]:
        dims, plans = self.options(), []
        for combo in product(*(dims[d] for d in dims)):
            choices = self.default_choices() | {d: o["id"] for d, o in zip(dims, combo, strict=True)}
            count = self.counted(choices)
            plans.append({"choices": choices, "days": self.days(self.findings(choices), lead), "count": count,
                          "enough": count["eligible"] >= self.study.min_patients})
        return sorted(plans, key=lambda p: (not p["enough"], p["days"] if p["enough"] else 0,
                                            -p["count"]["eligible"], p["days"]))


def _clean_choices(desk: Desk, choices: dict) -> dict:
    dims = desk.options()
    for name, picked in choices.items():
        if name not in ("dates", "notes", "units") or (name in dims and picked not in {o["id"] for o in dims[name]}):
            raise InputError("plan", f"{name} = {picked} is not one of the choices")
    return {k: v for k, v in choices.items() if k in dims}


def _lead(lead: dict) -> dict:
    for name, days in lead.items():
        if name not in LEAD or type(days) is not int or not 0 <= days <= 365:
            raise InputError("lead times", "must be whole working days between 0 and 365")
    return LEAD | lead


def _open(ws, choices, study) -> tuple[Desk, dict]:
    desk = Desk(ws, study)
    return desk, desk.default_choices() | _clean_choices(desk, choices)


def treat_all(ws, choices, study=None) -> Treated:
    desk, choices = _open(ws, choices, study)
    return desk.treated(choices)


def count(ws, choices, study) -> dict:
    desk, choices = _open(ws, choices, study)
    return desk.counted(choices)


def _why_less(desk: Desk, choices: dict, n: dict) -> str:
    if n["eligible"] >= desk.study.min_patients:
        return ""
    if desk.cut_short():
        return "Counted on the part of the files that arrived whole."
    if desk.mode(choices) == "year" and desk.study.treatment_days is not None:
        return (f"With only the year left, nobody can say whether treatment began within {desk.study.treatment_days} "
                "days.")
    if desk.mode(choices) == "year" and (desk.study.lab_min is not None or desk.study.ecog_max is not None):
        return "With only the year left, nobody can say which readings came before treatment."
    if choices["notes"] == "leave_out" and desk.notes and desk.study.ecog_max is not None:
        return "The ECOG score is only written in the notes, so it stays unknown."
    if desk.study.ecog_max is not None and not desk.notes:
        return "No notes arrived, so the ECOG score stays unknown."
    return "Too few patients on this list meet the criteria."


def fingerprint(ws: dict, choices: dict) -> str:
    return sha(json.dumps([ws, choices], sort_keys=True))


def check(ws: dict, choices: dict, study: dict, lead: dict) -> dict:
    desk, lead = Desk(ws, study), _lead(lead)
    picked = _clean_choices(desk, choices)
    plans, dims = desk.plans(lead), desk.options()
    best = plans[0]
    active = desk.default_choices() | {d: best["choices"][d] for d in dims} | picked
    mine = next(p for p in plans if p["choices"] == active)
    smallest = desk.value("min_cell", HOUSE["min_cell"])

    def brief(plan):
        shown = feasibility.publish(plan["count"], smallest)
        return {"choices": {d: plan["choices"][d] for d in dims}, "days": plan["days"], "enough": plan["enough"],
                "eligible": shown["eligible"], "unknown": shown["unknown"],
                "why": _why_less(desk, plan["choices"], plan["count"])}

    findings = desk.findings(active)
    open_now = [f for f in findings if f["state"] == "open"]
    options = {d: [{**o, **brief(next(p for p in plans if p["choices"] == active | {d: o["id"]})),
                    "active": active[d] == o["id"], "best": best["choices"][d] == o["id"]} for o in dims[d]]
               for d in dims}
    fixes = [f["id"] for f in open_now if f["kind"] == "terraform"]
    changed = terraform.fix(ws["terraform"], fixes, desk.infra_rules) if fixes else ws["terraform"]
    return {
        "state": "hold" if open_now else "ready", "findings": findings, "choices": {d: active[d] for d in dims},
        "options": options, "plan": brief(mine), "best": brief(best), "is_best": mine is best,
        "terraform_diff": "\n".join(unified_diff(ws["terraform"].splitlines(), changed.splitlines(), "main.tf",
                                                 "main.tf, changed", lineterm="", n=2)),
        "count": _shown(desk, mine["count"]), "smallest": smallest,
        "messages": messages(desk, findings, active), "fingerprint": fingerprint(ws, active),
        "drafts": {f["id"]: _paper(desk, f["id"], active)[1] for f in open_now if f["kind"] == "paper"},
    }


def _shown(desk: Desk, count: dict) -> dict:
    shown = feasibility.publish(count, desk.value("min_cell", HOUSE["min_cell"]))
    names = ["All patients received", *(feasibility.STEPS[s] for s in desk.study.steps)]
    return {**shown, "steps": [{"name": n, "left": left} for n, left in zip(names, shown["steps"], strict=True)],
            "sql": count["sql"]}


# Changes the desk can write. Each one is checked again like anything else.


def _paper(desk: Desk, finding: str, choices: dict) -> tuple[dict, str]:
    """(new terms, wording for the agreement)"""
    if finding == "dates" and choices["dates"] == "offsets":
        return ({"day_offsets": "allowed"},
                "Side letter: elapsed days between a patient's own events may be released in place of dates.")
    if finding == "dates" and choices["dates"] == "amend":
        return ({"release_level": "limited_data_set", "dates": "shifted"},
                ("Amendment: the Hospital discloses a limited data set. All dates are shifted by one fixed offset per "
                "patient before release."))
    if finding == "note_permission":
        kinds = sorted({n["note_type"] for n in desk.notes if n.get("note_type") and not desk._excluded(n)})
        columns = ["note_id", "note_type", "note_date", "text"]
        return ({"note_types": kinds, "fields": columns},
                (f"Amendment: clinical notes are covered. Note types: {', '.join(kinds)}. "
                f"Fields: {', '.join(columns)}; department for the landing zone only."))
    raise InputError("plan", "there is nothing to sign for this point")


def sign(ws: dict, choices: dict, finding: str) -> dict:
    """Records wording that both sides have signed: a new clause, and the term that points to it."""
    desk, choices = _open(ws, choices, {})
    if not any(f["id"] == finding and f["state"] == "open" and f["kind"] == "paper" for f in desk.findings(choices)):
        raise InputError("plan", "there is nothing to sign for this point")
    changes, wording = _paper(desk, finding, choices)
    chapter = max((int(c.split(".")[0]) for c in desk.clauses), default=0) + 1
    number, sheet = f"{chapter}.1", read_yaml("terms.yaml", ws["terms"])
    lines = [f"{number} {wording}"]
    for name, value in changes.items():
        if name != "fields":
            sheet[name] = {"clause": number, "value": value}
            continue
        old = desk.terms.get("fields", Term("", {}))
        if old.value.get("notes"):
            continue
        # The field list keeps its own clause, so the full list is written out again for the sheet to cite.
        landing = [*old.landing_only, *(["department"] if "department" not in old.landing_only else [])]
        fields = {**old.value, "notes": value}
        every = [*dict.fromkeys(c for cols in fields.values() for c in cols), *landing]
        lines.append(f"{chapter}.2 Fields after this amendment: {', '.join(every)}.")
        sheet["fields"] = {"clause": f"{chapter}.2", "value": fields, "landing_only": landing}
    return {"agreement": ws["agreement"].rstrip("\n") + "\n\n" + "\n".join(lines) + "\n",
            "terms": yaml.safe_dump(sheet, sort_keys=False, width=110, default_flow_style=None)}


def apply_terraform(ws: dict) -> dict:
    desk = Desk(ws)
    wrong = [n for n in terraform.FIXABLE if desk.infra[n].ok is False]
    return {"terraform": terraform.fix(ws["terraform"], wrong, desk.infra_rules)}


def messages(desk: Desk, findings: list[dict], choices: dict) -> list[dict]:
    """Drafts by recipient. They carry counts and column names, never a value from a row."""
    out, name = [], desk.ws.get("name") or "the hospital"

    def draft(to, subject, lines):
        if lines:
            out.append({"to": to, "subject": subject, "body": "\n".join(lines)})

    asks = [f"- {f['it']}" for f in findings if f["it"]]
    draft(f"{name}, IT", "Your data delivery: what we need from you",
          asks and ["We checked your latest delivery. This is what we need from you:", *asks])
    told = [f"- {f['privacy']}" for f in findings if f["privacy"]]
    papers = [(f, _paper(desk, f["id"], choices)[1]) for f in findings if f["state"] == "open" and f["kind"] == "paper"]
    confirm = [f'- "{text}"' for f, text in papers if f["days"] == "privacy_days"]
    lines = ["We checked your latest delivery. Some of it should not have reached us:", *told,
             "It has not gone to researchers. We will delete it with the raw files."] if told else []
    lines += ["Please confirm this in writing before we release anything:", *confirm] if confirm else []
    draft(f"{name}, privacy officer", "Your data delivery: privacy points", lines)
    draft("Legal", f"Agreement with {name}: wording to agree",
          [f'- Proposed clause: "{text}" Reason: {f["found"]}' for f, text in papers if f["days"] == "legal_days"])
    return out


def _sample(pairs: list[dict]) -> list[dict]:
    """The notes that changed most, for a person to read against the original. Decided notes come first."""
    return sorted(pairs, key=lambda p: ("[REMOVED]" not in p["cleaned"], -p["cleaned"].count("[")))[:3]


def release(ws: dict, choices: dict, study: dict, lead: dict, decisions: dict) -> dict:
    """Checks everything from the start, treats the files, looks again, and only then writes a record."""
    if set(decisions.values()) - {"mask", "quarantine"}:
        raise InputError("plan", "a stopped note can be masked or kept back, nothing else")
    result = check(ws, choices, study, lead)
    waiting = [f["title"] for f in result["findings"] if f["state"] == "open"]
    if waiting:
        return {"status": "hold", "waiting": waiting}
    desk = Desk(ws, study)
    active = desk.default_choices() | result["choices"]
    out = desk.treated(active, decisions)
    if out.survivors:
        return {"status": "stopped", "survivors": out.survivors, "checked": len(out.tables["notes"]),
                "fingerprint": result["fingerprint"]}
    rows = {n: {"received": t.received, "cleared": len(out.tables[n]), "held_back": out.held[n]}
            for n, t in desk.tables.items()}
    inputs = {"agreement.md": ws["agreement"], "terms.yaml": ws["terms"], "main.tf": ws["terraform"],
              "manifest.yaml": ws["manifest"], **{f"{n}.csv": t for n, t in ws["files"].items() if t.strip()}}
    record = {
        "hospital": ws.get("name", ""), "cleared_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "plan": result["choices"], "date_rule": out.mode, "rows": rows,
        "decided_by_a_person": {n: d for n, d in decisions.items()},
        "terms": [{"point": f["title"], "clause": f["clause"], "state": f["state"], "found": f["found"]}
                  for f in result["findings"]],
        "inputs": {n: sha(t) for n, t in inputs.items()},
        "outputs": {f"{n}.json": sha(json.dumps(r, sort_keys=True)) for n, r in out.tables.items()},
    }
    return {"status": "released", "record": record, "count": _shown(desk, desk.counted(active, decisions)),
            "sample": _sample(out.pairs), "fingerprint": result["fingerprint"]}
