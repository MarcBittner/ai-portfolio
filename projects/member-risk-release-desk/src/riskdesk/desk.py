"""Desk state: serving versions, candidates, sign-offs, monthly service levels and the audit log."""

import hashlib
import json
import threading

from sklearn.metrics import roc_auc_score

from .data import MONTHS, SPECS, Warehouse
from .model import ALGORITHMS, PSI_LIMIT, Model, gates, psi

SIGNOFFS = ["Business owner", "Legal", "Compliance"]
DUE = "06:00"
# The scoring job times are invented; the late April run is the production support item.
JOB_DONE = {"2025-12": "04:12", "2026-01": "04:20", "2026-02": "04:18", "2026-03": "04:41", "2026-04": "07:35", "2026-05": "04:25"}


class Refused(Exception):
    pass


def _population(model: Model) -> str:
    return f"{MONTHS[model.train_cohort - 1]} members" if model.train_cohort else "Training population"


class Desk:
    def __init__(self, wh: Warehouse):
        self.wh = wh
        self.lock = threading.RLock()
        self.initial = {key: Model(wh, key, "logistic", False) for key in SPECS}
        self.reset()

    def reset(self):
        with self.lock:
            self.versions = {key: [("1.0", self.initial[key])] for key in SPECS}
            self.serving = {key: "1.0" for key in SPECS}
            self.candidate: dict[str, dict] = {}
            self.retired: set[str] = set()
            self.log: list[dict] = []
            self._log("system", "Sample data loaded", "Version 1.0 of each model is serving")

    def _log(self, who, action, detail):
        previous = self.log[-1]["hash"] if self.log else ""
        entry = {"n": len(self.log) + 1, "who": who, "action": action, "detail": detail}
        entry["hash"] = hashlib.sha256((previous + json.dumps(entry, sort_keys=True)).encode()).hexdigest()[:12]
        self.log.append(entry)

    def _serving(self, key) -> Model:
        return dict(self.versions[key])[self.serving[key]]

    def months(self, key) -> list[dict]:
        spec, model = SPECS[key], self._serving(key)
        rows = []
        for i, month in enumerate(MONTHS, start=1):
            x, names, mask = self.wh.frame(i, model.leaky)
            y = self.wh.labels[key][mask]
            drift = {n: psi(model.train_x[:, j], x[:, j]) for j, n in enumerate(names)}
            worst = max(drift, key=drift.get)
            auc = round(float(roc_auc_score(y, model.score(x))), 3)
            late = JOB_DONE[month] > DUE
            problems = []
            if auc < spec.floor:
                problems.append(f"accuracy below the {spec.floor:.2f} floor")
            if drift[worst] >= PSI_LIMIT:
                problems.append(f"{worst} has drifted")
            if late:
                problems.append(f"scores arrived after {DUE}")
            rows.append({"month": month, "auc": auc, "floor": spec.floor, "psi": round(drift[worst], 3), "psi_feature": worst,
                         "job_done": JOB_DONE[month], "late": late, "problems": problems})
        return rows

    def board(self) -> dict:
        with self.lock:
            models, work = [], []
            for key, spec in SPECS.items():
                latest = self.months(key)[-1]
                if key in self.retired:
                    status = "Retired"
                elif latest["problems"]:
                    status = "Needs action"
                else:
                    status = "Within service levels"
                models.append({"key": key, "name": spec.name, "predicts": spec.outcome, "outreach": spec.outreach,
                               "version": self.serving[key], "status": status, "auc": latest["auc"], "floor": spec.floor,
                               "psi": latest["psi"], "job_done": latest["job_done"]})
                if key not in self.retired:
                    for problem in latest["problems"]:
                        work.append({"model": spec.name, "item": problem[0].upper() + problem[1:], "owner": "ML engineer on call",
                                     "next": "Retrain on May members, then clear the release gates"})
                cand = self.candidate.get(key)
                if cand:
                    failed = [g["label"] for g in cand["gates"] if not g["pass"]]
                    missing = [s for s in SIGNOFFS if s not in cand["signed"]]
                    if failed:
                        work.append({"model": spec.name, "item": "Candidate blocked: " + failed[0], "owner": "Model author",
                                     "next": "Fix the dataset or the model and train again"})
                    elif missing:
                        work.append({"model": spec.name, "item": "Waiting for sign-off: " + ", ".join(missing), "owner": "Team manager",
                                     "next": "Send the leadership memo"})
            late = [m for m in MONTHS if JOB_DONE[m] > DUE]
            work.append({"model": "All models", "item": f"Scoring job finished late in {', '.join(late)}", "owner": "Platform engineer",
                         "next": "Retrospective: move the claims load earlier"})
            return {"models": models, "work": work, "rows": self.wh.counts}

    def train(self, key, algorithm, leaky, cohort, author):
        with self.lock:
            if algorithm not in ALGORITHMS:
                raise Refused("Unknown algorithm")
            model = Model(self.wh, key, algorithm, leaky, cohort)
            version = f"1.{len(self.versions[key])}"
            checks = gates(self.wh, model, self._serving(key))
            self.candidate[key] = {"version": version, "model": model, "gates": checks, "signed": {}, "author": author}
            data = MONTHS[cohort - 1] if cohort else "the training population"
            self._log(author, f"Trained {SPECS[key].name} {version}", f"{ALGORITHMS[algorithm]} on {data}, AUC {model.metrics['auc']:.3f}")

    def _cand(self, key):
        if key not in self.candidate:
            raise Refused("Train a candidate first")
        return self.candidate[key]

    def sign(self, key, role, who):
        with self.lock:
            cand = self._cand(key)
            if role not in SIGNOFFS:
                raise Refused("Unknown sign-off")
            if who.strip().lower() == cand["author"].strip().lower():
                raise Refused("The author of a model cannot sign it off")
            cand["signed"][role] = who.strip()
            self._log(who, f"Signed off as {role}", f"{SPECS[key].name} {cand['version']}")

    def release(self, key, who):
        with self.lock:
            cand = self._cand(key)
            reasons = [g["label"] for g in cand["gates"] if not g["pass"]]
            reasons += [f"{s} has not signed off" for s in SIGNOFFS if s not in cand["signed"]]
            if who.strip().lower() == cand["author"].strip().lower():
                reasons.append("The author of a model cannot release it")
            if reasons:
                self._log(who, f"Release of {SPECS[key].name} {cand['version']} refused", "; ".join(reasons))
                raise Refused("Release refused: " + "; ".join(reasons))
            self.versions[key].append((cand["version"], cand["model"]))
            self.serving[key] = cand["version"]
            self.retired.discard(key)
            self._log(who, f"Released {SPECS[key].name} {cand['version']}", "All gates passed and three sign-offs recorded")
            del self.candidate[key]

    def rollback(self, key, who):
        with self.lock:
            names = [v for v, _ in self.versions[key]]
            at = names.index(self.serving[key])
            if at == 0:
                raise Refused("There is no earlier version to roll back to")
            self.serving[key] = names[at - 1]
            self._log(who, f"Rolled back {SPECS[key].name}", f"now serving {names[at - 1]}")

    def retire(self, key, who):
        with self.lock:
            self.retired.add(key)
            self._log(who, f"Retired {SPECS[key].name}", "Outreach list stops after this month")

    def detail(self, key) -> dict:
        with self.lock:
            spec, serving = SPECS[key], self._serving(key)
            cand = self.candidate.get(key)
            view = None
            if cand:
                view = {"version": cand["version"], "algorithm": ALGORITHMS[cand["model"].algorithm], "author": cand["author"],
                        "metrics": cand["model"].metrics, "tested_on": _population(cand["model"]), "gates": cand["gates"],
                        "signed": cand["signed"]}
            return {"key": key, "name": spec.name, "predicts": spec.outcome, "outreach": spec.outreach, "capacity": spec.capacity,
                    "serving": {"version": self.serving[key], "algorithm": ALGORITHMS[serving.algorithm], "metrics": serving.metrics,
                                "tested_on": _population(serving)},
                    "retired": key in self.retired, "candidate": view, "signoffs": SIGNOFFS, "months": self.months(key)}

    def memo(self, key) -> str:
        with self.lock:
            d = self.detail(key)
            cand = d["candidate"]
            shown = cand or d["serving"]
            m = shown["metrics"]
            worst = min(m["recall_by_group"], key=m["recall_by_group"].get)
            lines = [
                f"Decision memo: {d['name']}, version {shown['version']}",
                "",
                f"What it does: ranks members by the chance of {d['predicts']}, so the team can give the top "
                f"{d['capacity']:.0%} {d['outreach']}.",
                f"How good it is: of those contacted, {m['precision_at_capacity']:.0%} go on to have the outcome, "
                f"against {m['rate']:.0%} of all members.",
                f"Where it is weakest: {worst} members, where it reaches {m['recall_by_group'][worst]:.0%} of those with the outcome.",
                "What it cannot do: it does not say why a member is at risk, and it must not be used to deny or limit care.",
                "",
            ]
            if cand:
                failed = [g["label"] + " (" + g["detail"] + ")" for g in cand["gates"] if not g["pass"]]
                missing = [s for s in SIGNOFFS if s not in cand["signed"]]
                if failed:
                    lines.append("Recommendation: do not release. Failed checks: " + "; ".join(failed) + ".")
                elif missing:
                    lines.append("Recommendation: release once these have signed: " + ", ".join(missing) + ".")
                else:
                    lines.append("Recommendation: release. Every check passed and every sign-off is recorded.")
            else:
                problems = d["months"][-1]["problems"]
                lines.append("Recommendation: keep serving." if not problems else "Recommendation: act now. " + "; ".join(problems) + ".")
            lines += ["", "All members and claims in this memo are invented."]
            return "\n".join(lines) + "\n"
