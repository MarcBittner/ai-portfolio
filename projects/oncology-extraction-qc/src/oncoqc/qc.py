"""Accuracy, release gate, drift and client report. Counting is done in SQL."""

import csv
import io
import math
import sqlite3
import threading

from .extractor import CRITICAL, FIELDS, VERSIONS, extract
from .synth import BATCHES, FAX_SITE, patients

DECISIONS = {
    "extractor_wrong": "Extractor wrong: use the reference value",
    "reference_wrong": "Reference wrong: keep the extracted value",
    "withhold": "Unclear in source: withhold the value",
}
BASELINE = BATCHES[:3]


def wilson(k: int, n: int) -> tuple[float, float]:
    if not n:
        return 0.0, 1.0
    z, p = 1.96, k / n
    mid = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    d = 1 + z * z / n
    return max(0.0, (mid - half) / d), min(1.0, (mid + half) / d)


COUNTS = """
SELECT field,
  SUM(truth IS NOT NULL AND pred IS NOT NULL) AS found,
  SUM(truth IS NOT NULL AND pred IS NULL) AS missed,
  SUM(truth IS NULL AND pred IS NOT NULL) AS spurious,
  SUM(truth IS NOT NULL AND pred IS NOT NULL AND truth = pred) AS correct
FROM value WHERE version = ? AND batch IN ({marks}) GROUP BY field
"""


class Desk:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.patients = {p.pid: p for p in patients()}
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.reset()

    def reset(self) -> None:
        with self.lock:
            self.db.executescript(
                """
                DROP TABLE IF EXISTS value;
                CREATE TABLE value (id INTEGER PRIMARY KEY, version TEXT, batch TEXT, site TEXT, pid TEXT,
                  field TEXT, truth TEXT, pred TEXT, doc_id TEXT, page INT, start INT, end INT, decision TEXT);
                CREATE INDEX value_slice ON value (version, batch, field);
                """
            )
            for version in VERSIONS:
                for p in self.patients.values():
                    hits = extract(p, version)
                    for f in FIELDS:
                        hit, truth = hits.get(f), p.truth.get(f)
                        if not hit and truth is None:
                            continue
                        span = (hit.doc_id, hit.page, hit.start, hit.end) if hit else (None, None, None, None)
                        self.db.execute(
                            "INSERT INTO value (version,batch,site,pid,field,truth,pred,doc_id,page,start,end)"
                            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                            (version, p.batch, p.site, p.pid, f, truth, hit.value if hit else None, *span),
                        )

    def _rows(self, sql: str, *args) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    def metrics(self, version: str, batches: list[str]) -> list[dict]:
        sql = COUNTS.format(marks=",".join("?" * len(batches)))
        by_field = {r["field"]: r for r in self._rows(sql, version, *batches)}
        out = []
        for f, label in FIELDS.items():
            r = by_field.get(f)
            if not r:
                continue
            documented = r["found"] + r["missed"]
            returned = r["found"] + r["spurious"]
            out.append(
                {
                    "field": f,
                    "label": label,
                    "critical": f in CRITICAL,
                    "n": documented,
                    "found": r["found"],
                    "missed": r["missed"],
                    "spurious": r["spurious"],
                    "correct": r["correct"],
                    "recall": r["found"] / documented if documented else 0.0,
                    "precision": r["found"] / returned if returned else 0.0,
                    "accuracy": r["correct"] / r["found"] if r["found"] else 0.0,
                    "accuracy_ci": wilson(r["correct"], r["found"]),
                }
            )
        return out

    def discrepancies(self, version: str, batch: str) -> list[dict]:
        rows = self._rows(
            "SELECT * FROM value WHERE version=? AND batch=? AND (truth IS NOT pred) ORDER BY pid, field",
            version,
            batch,
        )
        for r in rows:
            r["label"] = FIELDS[r["field"]]
            r["critical"] = r["field"] in CRITICAL
            r["kind"] = "Missed" if r["pred"] is None else "Not in reference" if r["truth"] is None else "Wrong value"
        return rows

    def source(self, value_id: int) -> dict | None:
        rows = self._rows("SELECT * FROM value WHERE id=?", value_id)
        if not rows:
            return None
        row = rows[0]
        patient = self.patients[row["pid"]]
        docs = [{"doc_id": d.doc_id, "title": d.title, "pages": d.pages} for d in patient.documents]
        return {"row": row, "site": patient.site, "documents": docs}

    def decide(self, value_id: int, decision: str) -> bool:
        with self.lock:
            cur = self.db.execute(
                "UPDATE value SET decision=? WHERE id=? AND truth IS NOT pred", (decision, value_id)
            )
            return cur.rowcount == 1

    def withhold_open(self, version: str, batch: str) -> int:
        fields = sorted(CRITICAL)
        with self.lock:
            cur = self.db.execute(
                "UPDATE value SET decision='withhold' WHERE version=? AND batch=? AND truth IS NOT pred"
                f" AND decision IS NULL AND field IN ({','.join('?' * len(fields))})",
                (version, batch, *fields),
            )
            return cur.rowcount

    def gate(self, version: str, batch: str) -> dict:
        rows = self.discrepancies(version, batch)
        open_critical = sum(1 for r in rows if r["critical"] and not r["decision"])
        return {
            "status": "HOLD" if open_critical else "RELEASE",
            "open_critical": open_critical,
            "open": sum(1 for r in rows if not r["decision"]),
            "reviewed": sum(1 for r in rows if r["decision"]),
            "withheld": sum(1 for r in rows if r["decision"] == "withhold"),
        }

    def drift(self, version: str) -> list[dict]:
        base = {m["field"]: m for m in self.metrics(version, BASELINE)}
        series = {b: {m["field"]: m for m in self.metrics(version, [b])} for b in BATCHES}
        out = []
        for f, label in FIELDS.items():
            expected = base[f]["correct"] / base[f]["n"]
            points = []
            for b in BATCHES:
                m = series[b][f]
                rate = m["correct"] / m["n"] if m["n"] else 0.0
                points.append({"batch": b, "rate": rate, "correct": m["correct"], "n": m["n"]})
            last = points[-1]
            alarm = expected - last["rate"] > 0.05 and wilson(last["correct"], last["n"])[1] < expected
            out.append(
                {
                    "field": f,
                    "label": label,
                    "baseline": expected,
                    "points": points,
                    "alarm": alarm,
                    "advice": self._advice(version, f) if alarm else "Within baseline. No action.",
                }
            )
        return out

    def _advice(self, version: str, f: str) -> str:
        row = self._rows(
            "SELECT COUNT(*) AS errors, SUM(site = ?) AS fax FROM value"
            " WHERE version=? AND field=? AND batch=? AND truth IS NOT pred",
            FAX_SITE,
            version,
            f,
            BATCHES[-1],
        )[0]
        errors, fax = row["errors"], row["fax"] or 0
        if fax * 2 > errors:
            return (
                f"Retrain: {fax} of {errors} errors in the latest batch come from the new faxed source."
                " Add its wording to the training and validation sets."
            )
        return f"Recalibrate: {errors} errors in the latest batch, spread across sources. Review the rules."

    def compare(self) -> dict:
        rows = self._rows(
            """
            SELECT c.field,
              SUM(c.truth IS c.pred) AS before_ok, SUM(n.truth IS n.pred) AS after_ok,
              SUM(c.truth IS NOT c.pred AND n.truth IS n.pred) AS fixed,
              SUM(c.truth IS c.pred AND n.truth IS NOT n.pred) AS broken,
              COUNT(*) AS n
            FROM (SELECT * FROM value WHERE version='current') c
            JOIN (SELECT * FROM value WHERE version='candidate') n USING (pid, field)
            GROUP BY c.field
            """
        )
        by_field = {r["field"]: r for r in rows}
        fields = [dict(by_field[f], label=FIELDS[f]) for f in FIELDS if f in by_field]
        regressions = self._rows(
            """
            SELECT n.id, n.pid, n.batch, n.field, n.truth, c.pred AS before, n.pred AS after
            FROM value c JOIN value n USING (pid, field)
            WHERE c.version='current' AND n.version='candidate' AND c.truth IS c.pred AND n.truth IS NOT n.pred
            ORDER BY n.pid
            """
        )
        for r in regressions:
            r["label"] = FIELDS[r["field"]]
        critical = sum(1 for r in regressions if r["field"] in CRITICAL)
        verdict = (
            f"Do not ship yet: the candidate breaks {critical} critical values that were right before."
            if critical
            else "Safe to ship: no critical value that was right before is now wrong."
        )
        return {"fields": fields, "regressions": regressions, "verdict": verdict}

    def released(self, version: str, batch: str) -> list[dict]:
        out = []
        for r in self._rows("SELECT * FROM value WHERE version=? AND batch=? ORDER BY pid, field", version, batch):
            if r["decision"] == "withhold":
                continue
            value = r["truth"] if r["decision"] == "extractor_wrong" else r["pred"]
            if value is None:
                continue
            doc_id, page = r["doc_id"], r["page"]
            if r["decision"] == "extractor_wrong":
                doc_id, page = None, None
            out.append(
                {
                    "patient": r["pid"],
                    "field": r["field"],
                    "value": value,
                    "source_document": doc_id,
                    "page": page,
                    "origin": "reviewer" if r["decision"] == "extractor_wrong" else "extractor",
                }
            )
        return out

    def csv(self, version: str, batch: str) -> str:
        buf = io.StringIO()
        w = csv.DictWriter(buf, ["patient", "field", "value", "source_document", "page", "origin"])
        w.writeheader()
        w.writerows(self.released(version, batch))
        return buf.getvalue()

    def fhir(self, version: str, batch: str) -> dict:
        entries = []
        for r in self.released(version, batch):
            obs = {
                "resourceType": "Observation",
                "id": f"{r['patient']}-{r['field']}".lower().replace("_", "-"),
                "status": "final",
                "code": {"text": FIELDS[r["field"]]},
                "subject": {"identifier": {"value": r["patient"]}},
                "valueString": r["value"],
            }
            if r["source_document"]:
                obs["derivedFrom"] = [{"display": f"{r['source_document']} page {r['page']}"}]
            else:
                obs["note"] = [{"text": "Value set by reviewer during quality control."}]
            entries.append({"resource": obs})
        return {"resourceType": "Bundle", "type": "collection", "entry": entries}

    def report(self, version: str, batch: str) -> str:
        gate = self.gate(version, batch)
        lines = [
            f"# Extraction validation report, batch {batch}",
            "",
            f"Extractor: {VERSIONS[version]}. Release status: {gate['status']}"
            + (f" ({gate['open_critical']} critical discrepancies still open)." if gate["open_critical"] else "."),
            "",
            "## Accuracy against the reference standard",
            "",
            "| Field | Documented | Recall | Precision | Value accuracy (95% interval) |",
            "|---|---|---|---|---|",
        ]
        for m in self.metrics(version, [batch]):
            lo, hi = m["accuracy_ci"]
            lines.append(
                f"| {m['label']} | {m['n']} | {m['recall']:.0%} | {m['precision']:.0%} |"
                f" {m['accuracy']:.0%} ({lo:.0%} to {hi:.0%}) |"
            )
        lines += ["", "## Drift against July to September", ""]
        alarms = [d for d in self.drift(version) if d["alarm"]] if batch == BATCHES[-1] else []
        if batch != BATCHES[-1]:
            lines.append("Drift is assessed on the latest batch only.")
        elif not alarms:
            lines.append("No field fell outside its baseline.")
        for d in alarms:
            lines.append(f"- {d['label']}: {d['baseline']:.0%} to {d['points'][-1]['rate']:.0%}. {d['advice']}")
        small = [m["label"] for m in self.metrics(version, [batch]) if m["n"] < 20]
        low = [f"{m['label']} ({m['recall']:.0%})" for m in self.metrics(version, [batch]) if m["recall"] < 0.9]
        lines += [
            "",
            "## Limitations",
            "",
            "- The records are invented. The figures describe this demo, not any real extractor.",
            f"- Fields where more than 1 in 10 documented values were missed: {', '.join(low) or 'none'}.",
            "- The reference standard is a single set of values. No second reader or agreement score.",
            f"- Fields with fewer than 20 documented cases, so wide intervals: {', '.join(small) or 'none'}.",
            f"- Values withheld by review: {gate['withheld']}. They are absent from the exports.",
            f"- Discrepancies reviewed: {gate['reviewed']}. Still open: {gate['open']}.",
            "- Exports carry study codes only: no names, dates of birth or record numbers. This is not a"
            " de-identification determination.",
            "",
        ]
        return "\n".join(lines)
