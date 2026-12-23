"""Two invented trials, the checks run before analysis, the reviewer's decisions and the standard KPIs."""

import csv
import datetime as dt
import io
import math
from functools import cache

import numpy as np

from .synth import GRADES, photo
from .vision import Grader, quality, train

STUDIES = {
    "GL-201": {"title": "Frown lines, injectable vs placebo", "seed": 201, "subjects": 24, "start": "2026-03-02"},
    "GL-305": {"title": "Frown lines, new dose vs placebo", "seed": 305, "subjects": 20, "start": "2026-04-06"},
}
VISITS = (("Baseline", 0, 0), ("Day 30", 30, 5), ("Day 90", 90, 10))
SEVERITY = {"block": 0, "query": 1}


@cache
def grader() -> Grader:
    return train()


def _records(study_id: str) -> list[dict]:
    spec = STUDIES[study_id]
    rng = np.random.default_rng(spec["seed"])
    start = dt.date.fromisoformat(spec["start"])
    rows = []
    for s in range(spec["subjects"]):
        subject = f"{study_id}-{101 + s}"
        arm = "Active" if s % 2 == 0 else "Placebo"
        enrolled = start + dt.timedelta(days=int(rng.integers(0, 40)))
        base = int(rng.choice([2, 3], p=[0.55, 0.45]))
        for visit, day, _ in VISITS:
            drop = 0
            if day and arm == "Active":
                drop = int(rng.choice([0, 1, 2], p=[0.1, 0.45, 0.45] if day == 30 else [0.25, 0.5, 0.25]))
            elif day:
                drop = int(rng.choice([0, 1], p=[0.85, 0.15]))
            true = max(0, base - drop)
            rows.append(
                {
                    "id": f"{subject}-{day:02d}",
                    "subject": subject,
                    "site": f"Site {1 + s % 3}",
                    "arm": arm,
                    "visit": visit,
                    "day": day,
                    "date": (enrolled + dt.timedelta(days=day + int(rng.integers(-2, 3)))).isoformat(),
                    "baseline_date": enrolled.isoformat(),
                    "seed": spec["seed"] * 1000 + s * 10 + day // 30,
                    "true": true,
                    "investigator": true,
                    "fault": None,
                }
            )
    return _plant(rows)


def _plant(rows: list[dict]) -> list[dict]:
    """Put a known set of real-world problems into the feed so there is something to catch."""
    by = {(r["subject"].rsplit("-", 1)[1], r["day"]): r for r in rows}
    by["103", 30]["fault"] = "blurred"
    by["108", 0]["fault"] = "underexposed"
    by["114", 90]["fault"] = "overexposed"
    for key in (("105", 30), ("110", 0), ("117", 30)):
        r = by[key]
        r["investigator"] = r["true"] + 2 if r["true"] <= 1 else r["true"] - 2
    by["112", 30]["date"] = (dt.date.fromisoformat(by["112", 30]["date"]) + dt.timedelta(days=19)).isoformat()
    by["107", 90]["seed"] = by["107", 30]["seed"]
    by["107", 90]["true"] = by["107", 30]["true"]
    by["116", 90]["investigator"] = None
    return [r for r in rows if (r["subject"].rsplit("-", 1)[1], r["day"]) != ("119", 90)]


def image(row: dict) -> np.ndarray:
    return photo(row["seed"], row["true"], row["fault"])


@cache
def _measured(study_id: str) -> tuple:
    out = []
    for r in _records(study_id):
        img = image(r)
        grade, confidence = grader().grade(img)
        out.append(
            {**r, "quality": quality(img), "model": grade, "confidence": confidence, "digest": hash(img.tobytes())}
        )
    return tuple(out)


def _flags(row: dict, seen: dict) -> list[dict]:
    flags = []

    def add(code, severity, text):
        flags.append({"code": code, "severity": severity, "text": text})

    faults = row["quality"]["faults"]
    if faults:
        add("photo_quality", "block", f"Photo is {' and '.join(faults)}: it cannot be graded")
    first = seen.setdefault(row["digest"], row["id"])
    if first != row["id"]:
        add("duplicate_photo", "block", f"Same photo file as {first}")
    if row["investigator"] is None:
        add("missing_grade", "block", "No investigator grade was entered")
    elif not faults and abs(row["investigator"] - row["model"]) >= 2:
        add(
            "grade_disagreement",
            "query",
            f"Investigator says {GRADES[row['investigator']]}, the model reads {GRADES[row['model']]}",
        )
    late = (dt.date.fromisoformat(row["date"]) - dt.date.fromisoformat(row["baseline_date"])).days - row["day"]
    window = next(w for _, day, w in VISITS if day == row["day"])
    if row["day"] and abs(late) > window:
        add("visit_window", "query", f"Photo taken {late:+d} days from plan, window is ±{window}")
    return flags


class Study:
    def __init__(self, study_id: str):
        self.id = study_id
        self.decisions: dict[str, dict] = {}
        seen: dict = {}
        self.rows = [{**r, "flags": _flags(r, seen)} for r in _measured(study_id)]
        self.by_id = {r["id"]: r for r in self.rows}
        have = {(r["subject"], r["day"]) for r in self.rows}
        self.missing = [
            {"id": f"{s}-{day:02d}", "subject": s, "visit": visit}
            for s in sorted({r["subject"] for r in self.rows})
            for visit, day, _ in VISITS
            if (s, day) not in have
        ]

    def status(self, row: dict) -> str:
        if row["id"] in self.decisions:
            return self.decisions[row["id"]]["action"]
        return "open" if row["flags"] else "clean"

    def final_grade(self, row: dict) -> int | None:
        d = self.decisions.get(row["id"])
        if d and d["action"] == "excluded":
            return None
        if d and d["action"] == "corrected":
            return d["grade"]
        if any(f["severity"] == "block" for f in row["flags"]):
            return None
        return row["investigator"]

    def decide(self, record_id: str, action: str, grade: int | None, reason: str) -> dict:
        row = self.by_id[record_id]
        codes = {f["code"] for f in row["flags"]}
        if not codes:
            raise ValueError("This record has no open flag")
        if not reason.strip():
            raise ValueError("A reason is required for the audit trail")
        if action == "confirmed" and codes & {"photo_quality", "duplicate_photo", "missing_grade"}:
            raise ValueError("This record cannot be confirmed: correct the grade or exclude it")
        if action == "corrected":
            if codes & {"photo_quality", "duplicate_photo"}:
                raise ValueError("A grade cannot be corrected from an unusable photo: exclude it")
            if grade not in range(len(GRADES)):
                raise ValueError("Choose a grade to correct to")
        entry = {
            "record": record_id,
            "action": action,
            "grade": grade if action == "corrected" else None,
            "was": row["investigator"],
            "reason": reason.strip(),
            "at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
        }
        self.decisions[record_id] = entry
        return entry

    def open_count(self) -> int:
        return sum(self.status(r) == "open" for r in self.rows)

    def kpis(self) -> dict:
        usable = [r for r in self.rows if not r["quality"]["faults"]]
        graded = [r for r in usable if r["investigator"] is not None]
        return {
            "records": len(self.rows),
            "expected": len(self.rows) + len(self.missing),
            "flagged": sum(bool(r["flags"]) for r in self.rows),
            "open": self.open_count(),
            "photo_pass_rate": round(len(usable) / len(self.rows), 3),
            "agreement": round(sum(r["investigator"] == r["model"] for r in graded) / len(graded), 3),
        }

    def results(self) -> dict:
        """Arm-level results stay hidden until no flag is open, so review decisions are made blind to arm."""
        if self.open_count():
            return {"locked": False, "open": self.open_count()}
        grades = {(r["subject"], r["day"]): self.final_grade(r) for r in self.rows}
        arms = {r["subject"]: r["arm"] for r in self.rows}
        table = []
        for visit, day, _ in VISITS[1:]:
            for arm in ("Active", "Placebo"):
                pairs = [
                    (grades.get((s, 0)), grades.get((s, day))) for s, a in arms.items() if a == arm
                ]
                pairs = [(b, v) for b, v in pairs if b is not None and v is not None]
                n, k = len(pairs), sum(b - v >= 1 for b, v in pairs)
                low, high = wilson(k, n)
                table.append(
                    {"visit": visit, "arm": arm, "responders": k, "n": n, "rate": round(k / n, 3) if n else None,
                     "low": low, "high": high}
                )
        return {"locked": True, "table": table}

    def dataset_csv(self) -> str:
        if self.open_count():
            raise ValueError("The dataset is released only when no flag is open")
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["study", "subject", "site", "arm", "visit", "study_day", "photo_date", "investigator_grade",
                    "model_grade", "analysis_grade", "review_action", "review_reason"])
        for r in self.rows:
            d = self.decisions.get(r["id"], {})
            w.writerow([self.id, r["subject"], r["site"], r["arm"], r["visit"], r["day"], r["date"],
                        r["investigator"], r["model"], self.final_grade(r), d.get("action", ""),
                        d.get("reason", "")])
        return out.getvalue()


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float | None, float | None]:
    if not n:
        return None, None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)
