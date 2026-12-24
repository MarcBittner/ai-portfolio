"""Turns inclusion criteria into SQL and counts patients on the treated tables, never on the raw files.

Each criterion answers true, false or NULL. NULL means the data cannot tell, which is not the same as a no.
"""

import json
import re
import threading
from dataclasses import dataclass

import duckdb

from .sources import InputError

STEPS = {"diagnosis": "Diagnosis", "age": "Age at diagnosis", "treatment": "Treatment start",
         "lab": "Hemoglobin", "ecog": "ECOG score from notes"}


@dataclass(frozen=True)
class Study:
    icd_prefix: str = "C34"
    age_min: int = 18
    age_max: int = 75
    treatment_days: int | None = 42
    lab_min: float | None = 9.0
    ecog_max: int | None = 1
    min_patients: int = 40

    @classmethod
    def read(cls, data: dict) -> "Study":
        try:
            study = cls(**data)
        except TypeError as e:
            raise InputError("study", "has a criterion this desk does not know") from e
        # The values are written into the SQL text the reader can copy, so they are pinned down here.
        if not isinstance(study.icd_prefix, str) or not re.fullmatch(r"[A-Z]\d[0-9A-Z]?(\.?[0-9A-Z]{1,4})?",
                                                                     study.icd_prefix):
            raise InputError("study", "the diagnosis must look like C34 or C34.1")
        labels = {"age_min": "the youngest age", "age_max": "the oldest age", "treatment_days": "days to treatment",
                  "lab_min": "the lowest hemoglobin", "ecog_max": "the highest ECOG score",
                  "min_patients": "the patients the study needs"}
        limits = {"age_min": (0, 120), "age_max": (0, 120), "treatment_days": (0, 3650), "lab_min": (0, 30),
                  "ecog_max": (0, 4), "min_patients": (1, 100000)}
        for name, (low, high) in limits.items():
            value = getattr(study, name)
            if value is None and name in ("treatment_days", "lab_min", "ecog_max"):
                continue
            kinds = (int, float) if name == "lab_min" else (int,)
            if type(value) not in kinds or not low <= value <= high:
                raise InputError("study", f"{labels[name]} must be between {low} and {high}")
        if study.age_min > study.age_max:
            raise InputError("study", "the youngest age is above the oldest")
        return study

    @property
    def steps(self) -> list[str]:
        off = {"treatment": self.treatment_days, "lab": self.lab_min, "ecog": self.ecog_max}
        return [s for s in STEPS if off.get(s, 0) is not None]


def compile_sql(study: Study, mode: str, sent: set[str]) -> str:
    code = study.icd_prefix.replace(".", "")
    order = "yr" if mode == "year" else "pos"
    if mode == "year":
        spread = "dx.at - p.birth_year"
        age = (f"CASE WHEN {spread} - 1 >= {study.age_min} AND {spread} <= {study.age_max} THEN true\n"
               f"         WHEN {spread} < {study.age_min} OR {spread} - 1 > {study.age_max} THEN false\n"
               f"         WHEN p.age_over_89 AND {study.age_max} < 90 THEN false END")
        # One calendar year later can be one day later, so a year apart only rules out short windows.
        within = (f"CASE WHEN tx.at IS NULL THEN false\n"
                  f"         WHEN (tx.at - dx.at - 1) * 365 >= {study.treatment_days} THEN false END")
    else:
        age = f"p.age_at_diagnosis BETWEEN {study.age_min} AND {study.age_max}"
        within = f"tx.at IS NOT NULL AND tx.at - dx.at <= {study.treatment_days}"
    if "treatments" not in sent:
        within = "CAST(NULL AS BOOLEAN)"

    def last_before(name: str, table: str, value: str, passes: str) -> str:
        """The reading on the last day up to treatment start. Two readings that disagree leave it open."""
        if mode == "year":
            # Same-year readings may lie on either side of the treatment.
            return (f"{name} AS (\n  SELECT subject,\n"
                    f"         CASE WHEN bool_or({order} < tx.at) AND count({value}) = count(*) THEN\n"
                    f"           CASE WHEN bool_and({passes}) THEN true WHEN NOT bool_or({passes}) THEN false END\n"
                    f"         END AS ok\n  FROM {table} JOIN tx USING (subject)\n"
                    f"  WHERE {order} <= tx.at GROUP BY subject)")
        return (f"{name} AS (\n  SELECT subject,\n"
                f"         CASE WHEN count({value}) = count(*) AND bool_and({passes}) = bool_or({passes})\n"
                f"              THEN bool_and({passes}) END AS ok\n"
                f"  FROM (SELECT x.*, rank() OVER (PARTITION BY subject ORDER BY x.{order} DESC) AS late\n"
                f"        FROM {table} x JOIN tx USING (subject) WHERE x.{order} <= tx.at)\n"
                f"  WHERE late = 1 GROUP BY subject)")

    ctes = [(f"dx AS (\n  SELECT subject, min({order}) AS at FROM diagnoses\n"
            f"  WHERE starts_with(replace(icd10, '.', ''), '{code}') GROUP BY subject)"),
            (f"tx AS (\n  SELECT subject, min(t.{order}) AS at FROM treatments t JOIN dx USING (subject)\n"
            f"  WHERE t.{order} >= dx.at GROUP BY subject)")]
    judged = {"diagnosis": "dx.subject IS NOT NULL", "age": age, "treatment": within, "lab": "lab.ok",
              "ecog": "ecog.ok"}
    joins = "LEFT JOIN dx USING (subject) LEFT JOIN tx USING (subject)"
    if study.lab_min is not None:
        ctes.append(last_before("lab", "(SELECT * FROM labs WHERE test_code = 'HGB')", "value",
                                f"value >= {float(study.lab_min)}"))
        joins += " LEFT JOIN lab USING (subject)"
    if study.ecog_max is not None:
        ctes.append(last_before("ecog", "ecog_readings", "score", f"score <= {study.ecog_max}"))
        joins += " LEFT JOIN ecog USING (subject)"
    steps = study.steps
    columns = ",\n    ".join(f"{judged[s]} AS {s}_ok" for s in steps)
    ctes.append(f"judged AS (\n  SELECT subject,\n    {columns}\n  FROM patients p\n  {joins})")
    all_true = [" AND ".join(f"{s}_ok" for s in steps[:i + 1]) for i in range(len(steps))]
    counts = ",\n  ".join([*(f"count(*) FILTER (WHERE {t}) AS after_{s}" for s, t in zip(steps, all_true, strict=True)),
                           f"count(*) FILTER (WHERE ({all_true[-1]}) IS NULL) AS cannot_tell"])
    return "WITH " + ",\n".join(ctes) + f"\nSELECT count(*) AS total,\n  {counts}\nFROM judged;"


COLUMNS = {
    "patients": {"subject": "VARCHAR", "birth_year": "INTEGER", "age_over_89": "BOOLEAN",
                 "age_at_diagnosis": "INTEGER"},
    "diagnoses": {"subject": "VARCHAR", "icd10": "VARCHAR", "pos": "", "yr": "INTEGER"},
    "treatments": {"subject": "VARCHAR", "pos": "", "yr": "INTEGER"},
    "labs": {"subject": "VARCHAR", "test_code": "VARCHAR", "value": "DOUBLE", "pos": "", "yr": "INTEGER"},
    "ecog_readings": {"subject": "VARCHAR", "score": "INTEGER", "pos": "", "yr": "INTEGER"},
}
_db = None
# One query at a time: two of them would share, and overrun, the one memory limit.
_lock = threading.Lock()


def _connect():
    global _db
    if _db is None:
        _db = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "80MB",
                                                 "enable_external_access": False})
    return _db.cursor()


def run(tables: dict[str, list[dict]], study: Study, mode: str, sent: set[str]) -> dict:
    """tables hold COLUMNS; pos is an ISO date or a day number, whichever the date rule left."""
    sql = compile_sql(study, mode, sent)
    pos_type = "INTEGER" if mode == "offset" else "DATE"
    with _lock, _connect() as con:
        for name, columns in COLUMNS.items():
            typed = {c: t or pos_type for c, t in columns.items()}
            rows = tables.get(name, [])
            # Temporary tables belong to one cursor, so one visitor's rows never reach another.
            con.execute(f"CREATE TEMP TABLE {name} ({', '.join(f'{c} {t}' for c, t in typed.items())})")
            if rows:
                # One JSON value per table: DuckDB looks up optional packages again for every value it is handed.
                shape = json.dumps([typed])
                given = json.dumps([{c: r.get(c) for c in typed} for r in rows])
                con.execute(f"INSERT INTO {name} SELECT unnest(from_json(?, '{shape}'), recursive := true)", [given])
        total, *steps, unknown = con.execute(sql).fetchone()
    return {"total": total, "steps": [total, *steps], "eligible": steps[-1], "unknown": unknown, "sql": sql}


def publish(count: dict, smallest: int) -> dict:
    """Withholds groups under the agreed size, and the neighbours they could be worked out from."""
    def small(n):
        return 0 < n < smallest

    total = count["total"]
    cells = {"unknown": count["unknown"], "excluded": total - count["eligible"] - count["unknown"],
             "eligible": count["eligible"]}
    if small(total):
        return {"total": None, "steps": [None] * len(count["steps"]), **dict.fromkeys(cells)}
    hidden = {name for name, n in cells.items() if small(n)}
    for name in cells:
        together = sum(cells[h] for h in hidden)
        # Two groups of 10 under a limit of 11 are the only way to reach 20, so that sum gives both away.
        if hidden and (len(hidden) < 2 or small(together) or together == 2 * (smallest - 1)):
            hidden.add(name)
    last = None if "eligible" in hidden else cells["eligible"]
    steps, before = [total], total
    for n in count["steps"][1:-1]:
        fine = not small(n) and not small(before - n) and (last is None or not small(n - last))
        steps.append(n if fine else None)
        before = n if fine else before
    return {"total": total, "steps": [*steps, last], **{k: None if k in hidden else v for k, v in cells.items()}}
