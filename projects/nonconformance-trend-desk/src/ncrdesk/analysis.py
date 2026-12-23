import sqlite3
from collections import Counter

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix, hstack
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics import silhouette_score
from sklearn.metrics.pairwise import cosine_similarity

from . import data

BASELINE_WEEKS = 16
RECENT_WEEKS = 12
MIN_SIMILARITY = 0.12

VALIDATE_SQL = """
SELECT n.*, p.name AS part_name,
       CASE
         WHEN n.description = '' THEN 'No description'
         WHEN ROW_NUMBER() OVER (PARTITION BY n.ncr_id ORDER BY n.rowid) > 1 THEN 'Duplicate record number'
         WHEN NOT EXISTS (SELECT 1 FROM plm q WHERE q.part_number = n.part_number) THEN 'Part number not in PLM'
         WHEN p.part_number IS NULL THEN 'Revision not released in PLM'
       END AS problem
FROM ncr n LEFT JOIN plm p ON p.part_number = n.part_number AND p.revision = n.revision
ORDER BY n.opened, n.ncr_id
"""


def load():
    records, builds = data.build()
    with sqlite3.connect(":memory:") as db:
        pd.DataFrame(records).to_sql("ncr", db, index=False)
        pd.DataFrame(data.parts()).to_sql("plm", db, index=False)
        rows = pd.read_sql(VALIDATE_SQL, db)
    return rows, pd.DataFrame(builds)


class Desk:
    def __init__(self):
        rows, self.builds = load()
        self.rejected = rows[rows.problem.notna()].reset_index(drop=True)
        self.ncr = rows[rows.problem.isna()].drop(columns="problem").reset_index(drop=True)
        self.ncr["week"] = pd.to_datetime(self.ncr.opened).dt.to_period("W-SUN").dt.start_time.dt.strftime("%Y-%m-%d")
        self.vectorizer = TfidfVectorizer(stop_words=list(ENGLISH_STOP_WORDS), ngram_range=(1, 2), sublinear_tf=True)
        self.matrix = self.vectorizer.fit_transform(self.ncr.description)
        self._group()

    def _group(self):
        features = hstack([self.matrix, csr_matrix(pd.get_dummies(self.ncr.part_number, dtype=float).to_numpy())]).tocsr()
        best = None
        for k in range(3, 9):
            model = KMeans(n_clusters=k, n_init=10, random_state=0).fit(features)
            score = silhouette_score(features, model.labels_)
            if best is None or score > best[0]:
                best = (score, model)
        self.silhouette, model = float(best[0]), best[1]
        self.ncr["group"] = model.labels_
        terms = self.vectorizer.get_feature_names_out()
        self.labels = {}
        for g, centre in enumerate(model.cluster_centers_):
            words = []
            for i in np.argsort(centre[:len(terms)])[::-1]:
                if not any(set(terms[i].split()) & set(w.split()) for w in words):
                    words.append(terms[i])
                if len(words) == 3:
                    break
            self.labels[g] = ", ".join(words)

    def chart(self, group=None):
        """u chart: findings per 100 units built, limits from the first BASELINE_WEEKS weeks."""
        rows = self.ncr if group is None else self.ncr[self.ncr.group == group]
        weekly = self.builds.assign(findings=self.builds.week.map(rows.week.value_counts()).fillna(0).astype(int))
        base = weekly.head(BASELINE_WEEKS)
        u = base.findings.sum() / base.units.sum()
        weekly["rate"] = 100 * weekly.findings / weekly.units
        weekly["limit"] = 100 * (u + 3 * np.sqrt(u / weekly.units))
        weekly["signal"] = weekly.rate > weekly.limit
        return {"centre": round(100 * float(u), 2), "weeks": weekly.round(2).to_dict("records")}

    def suspects(self, rows):
        out = []
        for column, title in (("part_number", "Part"), ("revision", "Revision"), ("station", "Station"),
                              ("supplier", "Supplier")):
            value, count = Counter(rows[column]).most_common(1)[0]
            out.append({"field": title, "value": value, "share": round(count / len(rows), 2)})
        return out

    def issues(self):
        cut = self.builds.week.iloc[-RECENT_WEEKS]
        before = self.builds.week.iloc[-2 * RECENT_WEEKS]
        out = []
        for g in sorted(self.labels):
            rows = self.ncr[self.ncr.group == g]
            recent = int((rows.week >= cut).sum())
            prior = int(((rows.week >= before) & (rows.week < cut)).sum())
            chart = self.chart(g)
            signals = sum(w["signal"] for w in chart["weeks"][-RECENT_WEEKS:])
            risk = "Rising" if signals >= 2 and recent > prior else "Steady"
            top = {s["field"]: s["value"] for s in self.suspects(rows)}
            out.append({"id": int(g), "label": self.labels[g], "total": len(rows), "recent": recent, "prior": prior,
                        "open": int((rows.status == "Open").sum()), "signals": int(signals), "risk": risk,
                        "part": top["Part"], "station": top["Station"]})
        return sorted(out, key=lambda i: (i["risk"] != "Rising", -i["signals"], -i["recent"]))

    def similar(self, text, limit=3):
        """Closed records closest to the text, one per distinct corrective action."""
        scores = cosine_similarity(self.vectorizer.transform([text]), self.matrix)[0]
        hits, seen = [], set()
        for i in np.argsort(-scores, kind="stable"):
            row = self.ncr.iloc[i]
            if scores[i] < MIN_SIMILARITY or len(hits) == limit:
                break
            if row.status != "Closed" or row.corrective_action in seen:
                continue
            seen.add(row.corrective_action)
            hits.append({"ncr_id": row.ncr_id, "opened": row.opened, "part_number": row.part_number,
                         "similarity": round(float(scores[i]), 2), "description": row.description,
                         "root_cause": row.root_cause, "corrective_action": row.corrective_action})
        return hits

    def issue(self, group):
        rows = self.ncr[self.ncr.group == group]
        if rows.empty:
            return None
        latest = rows.sort_values("opened", ascending=False)
        recent = latest[latest.week >= self.builds.week.iloc[-RECENT_WEEKS]]
        return {"id": group, "label": self.labels[group], "chart": self.chart(group),
                "suspects": self.suspects(recent if len(recent) else rows),
                "records": latest.head(8)[["ncr_id", "opened", "part_number", "revision", "status",
                                           "description"]].to_dict("records"),
                "history": self.similar(" ".join(latest.description.head(20)))}

    def report(self, group):
        detail = self.issue(group)
        if detail is None:
            return None
        info = next(i for i in self.issues() if i["id"] == group)
        lines = [
            f"Investigation draft: {detail['label']}",
            "",
            (f"Problem: {info['total']} nonconformances in 52 weeks, {info['recent']} in the last {RECENT_WEEKS} weeks "
             f"against {info['prior']} in the {RECENT_WEEKS} before. Weeks above the control limit recently: "
             f"{info['signals']}."),
            "",
            "Where it concentrates (recent records):",
            *[f"- {s['field']}: {s['value']} ({s['share']:.0%})" for s in detail["suspects"]],
            "",
            "What closed similar records (check each still applies):",
            *[f"- [{h['ncr_id']}] Cause: {h['root_cause']} Action: {h['corrective_action']}"
              for h in detail["history"]],
            "",
            "Evidence records: " + ", ".join(r["ncr_id"] for r in detail["records"]),
            "Root cause: to be confirmed by the investigator.",
        ]
        return "\n".join(lines)

    def checks(self):
        return {"loaded": len(self.ncr) + len(self.rejected), "used": len(self.ncr),
                "rejected": self.rejected[["ncr_id", "part_number", "revision", "problem"]].to_dict("records"),
                "groups": len(self.labels), "silhouette": round(self.silhouette, 2)}

    def export_csv(self):
        rows = self.ncr.assign(issue=self.ncr.group.map(self.labels)).drop(columns="group")
        return rows.to_csv(index=False)
