"""Five ways to score a request, one cost function to compare them, and the label clock."""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression

from .data import DAYS, KINDS, TRAIN_END, VALID_END
from .features import NAMES, OFFLINE_SQL, ONLINE_SQL

METHODS = {
    "bot": "Human-or-bot check",
    "rules": "Rules",
    "anomaly": "Anomaly detection",
    "graph": "Graph (shared device or network)",
    "model": "Supervised model",
}
THRESHOLDS = np.round(np.arange(0.02, 0.99, 0.02), 2)
LOSS = {"sms": 2.0, "login": 120.0, "signup": 25.0}
FRICTION = {"sms": 0.5, "login": 8.0, "signup": 12.0}
MATURE = 10**6


def _col(x: np.ndarray, name: str) -> np.ndarray:
    return x[:, NAMES.index(name)]


def bot_scores(x: np.ndarray) -> np.ndarray:
    return np.maximum(_col(x, "is_agent"), (_col(x, "ip_events") > 8).astype(float))


def rule_scores(x: np.ndarray) -> np.ndarray:
    sms = (_col(x, "is_sms") == 1) & (_col(x, "prefix_sends") >= 8) & (_col(x, "prefix_completion") < 0.3)
    login = (_col(x, "is_login") == 1) & (_col(x, "failed_logins") >= 3) & (_col(x, "new_device") == 1)
    shared = (_col(x, "device_events") >= 3) | (_col(x, "disposable_email") == 1)
    signup = (_col(x, "is_sms") + _col(x, "is_login") == 0) & shared
    return (sms | login | signup).astype(float)


def anomaly_scores(x: np.ndarray, train: np.ndarray) -> np.ndarray:
    names = ("ip_events", "device_events", "prefix_sends", "prefix_completion", "failed_logins")
    cols = [NAMES.index(n) for n in names]
    median = np.median(x[train][:, cols], axis=0)
    spread = np.maximum(np.abs(x[train][:, cols] - median).mean(axis=0) * 1.25, 0.1)
    z = (x[:, cols] - median) / spread
    z[:, names.index("prefix_completion")] *= -1
    top = np.clip(z, 0, None).max(axis=1)
    return 1 - np.exp(-top / 8)


def graph_scores(rows: list, clock: int | None = None) -> np.ndarray:
    """Share of earlier events on the same device or network already confirmed as fraud at decision time."""
    seen: dict[str, list[int]] = {}
    out = np.zeros(len(rows))
    for i, r in enumerate(rows):
        for key in (r["device"], r["ip"]):
            past = seen.setdefault(key, [])
            if past:
                now = clock if clock is not None else r["day"]
                bad = sum(1 for j in past[-40:] if rows[j]["fraud"] and rows[j]["confirmed_day"] <= now)
                out[i] = max(out[i], bad / len(past[-40:]))
            past.append(i)
    return out


class Lab:
    def __init__(self, db):
        self.rows = [dict(r) for r in db.execute("SELECT * FROM events ORDER BY id")]
        self.online = self._matrix(db, ONLINE_SQL)
        self.offline = self._matrix(db, OFFLINE_SQL)
        self.day = np.array([r["day"] for r in self.rows])
        self.kind = np.array([r["kind"] for r in self.rows])
        self.fraud = np.array([r["fraud"] for r in self.rows])
        self.confirmed = np.array([r["confirmed_day"] or MATURE for r in self.rows])
        self.train = self.day < TRAIN_END
        self.valid = (self.day >= TRAIN_END) & (self.day < VALID_END)
        self.test = self.day >= VALID_END
        # The model is fitted on what had been confirmed by the end of the validation window, not on the truth.
        known = self.labels_at(VALID_END)
        graph = graph_scores(self.rows)
        self.fit_online = self._fit(self.online, graph, known)
        self.fit_offline = self._fit(self.offline, graph_scores(self.rows, clock=MATURE), known)
        self.scores = {
            "bot": bot_scores(self.online),
            "rules": rule_scores(self.online),
            "anomaly": anomaly_scores(self.online, self.train),
            "graph": graph,
            "model": self._predict(self.fit_online, self.online, graph),
        }

    def _matrix(self, db, sql: str) -> np.ndarray:
        return np.array([[float(r[n]) for n in NAMES] for r in db.execute(sql)])

    def _design(self, x: np.ndarray, graph: np.ndarray) -> np.ndarray:
        x = x.copy()
        for n in ("ip_events", "device_events", "prefix_sends"):
            x[:, NAMES.index(n)] = np.log1p(x[:, NAMES.index(n)])
        return np.column_stack([x, graph])

    def _fit(self, x, graph, known):
        d = self._design(x, graph)
        mean, std = d[self.train].mean(axis=0), d[self.train].std(axis=0) + 1e-9
        clf = LogisticRegression(max_iter=1000).fit((d[self.train] - mean) / std, known[self.train])
        return clf, mean, std

    def _predict(self, fit, x, graph) -> np.ndarray:
        clf, mean, std = fit
        return clf.predict_proba((self._design(x, graph) - mean) / std)[:, 1]

    def contributions(self, i: int) -> list[dict]:
        clf, mean, std = self.fit_online
        d = self._design(self.online[i : i + 1], self.scores["graph"][i : i + 1])
        parts = clf.coef_[0] * ((d[0] - mean) / std)
        names = (*NAMES, "confirmed_fraud_neighbours")
        raw = (*self.online[i], self.scores["graph"][i])
        top = sorted(range(len(parts)), key=lambda j: -abs(parts[j]))[:4]
        return [{"feature": names[j], "value": round(float(raw[j]), 2), "push": round(float(parts[j]), 2)} for j in top]

    def labels_at(self, day: int) -> np.ndarray:
        return (self.fraud == 1) & (self.confirmed <= day)

    def metrics(self, score: np.ndarray, mask: np.ndarray, t: float, kind: str, labels: np.ndarray, fp_cost: float) -> dict:
        m = mask & (self.kind == kind)
        flag, y = score[m] >= t, labels[m].astype(bool)
        tp, fp = int((flag & y).sum()), int((flag & ~y).sum())
        fn, tn = int((~flag & y).sum()), int((~flag & ~y).sum())
        loss = fn * LOSS[kind]
        return {
            "threshold": float(t), "caught": tp, "missed": fn, "good_blocked": fp,
            "precision": tp / (tp + fp) if tp + fp else 0.0,
            "recall": tp / (tp + fn) if tp + fn else 0.0,
            "false_positive_rate": fp / (fp + tn) if fp + tn else 0.0,
            "fraud_loss": loss, "friction_cost": fp * fp_cost, "cost": loss + fp * fp_cost,
        }

    def best_threshold(self, score: np.ndarray, kind: str, fp_cost: float) -> float:
        known = self.labels_at(DAYS)
        return float(min(THRESHOLDS, key=lambda t: self.metrics(score, self.valid, t, kind, known, fp_cost)["cost"]))

    def compare(self, kind: str, fp_cost: float) -> dict:
        if kind not in KINDS:
            raise ValueError(kind)
        rows = []
        for key, name in METHODS.items():
            t = self.best_threshold(self.scores[key], kind, fp_cost)
            rows.append({"method": key, "name": name, **self.metrics(self.scores[key], self.test, t, kind, self.fraud, fp_cost)})
        best = min(rows, key=lambda r: r["cost"])
        rules = next(r for r in rows if r["method"] == "rules")
        if rules["cost"] <= best["cost"] * 1.1:
            pick, why = rules, "Rules are within 10% of the lowest cost, so the simpler and explainable choice wins."
        else:
            saved = rules["cost"] - best["cost"]
            pick, why = best, f"{best['name']} costs ${saved:,.0f} less than rules on the same requests, enough to justify it."
        return {"kind": kind, "fp_cost": fp_cost, "rows": rows, "pick": pick["method"], "pick_name": pick["name"], "why": why}

    def curve(self, kind: str, method: str, fp_cost: float) -> list[dict]:
        return [self.metrics(self.scores[method], self.test, t, kind, self.fraud, fp_cost) for t in THRESHOLDS]

    def honesty(self, kind: str, fp_cost: float) -> dict:
        score = self.scores["model"]
        t = self.best_threshold(score, kind, fp_cost)
        delay = [
            {"view": label, **self.metrics(score, self.test, t, kind, y, fp_cost)}
            for label, y in (("Labels confirmed by day 60", self.labels_at(DAYS)), ("All labels, once they arrive", self.fraud))
        ]
        # The offline shortcut: features see the whole day, and the graph sees labels that had not arrived yet.
        hindsight = graph_scores(self.rows, clock=MATURE)
        off = self._predict(self.fit_offline, self.offline, hindsight)
        served = self._predict(self.fit_offline, self.online, self.scores["graph"])
        t_off = self.best_threshold(off, kind, fp_cost)
        def measured(view, score):
            return {"view": view, **self.metrics(score, self.test, t_off, kind, self.fraud, fp_cost)}

        parity = [
            measured("Offline report: whole-day features, labels from the future", off),
            measured("Same model live: point-in-time features", served),
        ]
        picks = {k: self.best_threshold(s, kind, fp_cost) for k, s in self.scores.items() if k in ("rules", "model")}
        weekly = []
        for start in range(VALID_END, DAYS, 5):
            window = (self.day >= start) & (self.day < start + 5)
            row = {"days": f"{start + 1}-{min(start + 5, DAYS)}"}
            for k, tk in picks.items():
                row[k] = self.metrics(self.scores[k], window, tk, kind, self.fraud, fp_cost)["recall"]
            weekly.append(row)
        return {"delay": delay, "parity": parity, "weekly": weekly}
