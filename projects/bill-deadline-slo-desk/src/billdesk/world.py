"""Invented data and the rules that act on it. State is in memory and shared by all visitors."""

import random
from datetime import datetime, timedelta

from . import slo

NOW = datetime(2030, 3, 12, 6, 40)

STAGES = {
    "capture": {"name": "Capture", "sli": "bills read from the utility within 4 hours", "target": 0.99},
    "validate": {"name": "Validate", "sli": "bills that pass data checks without a re-run", "target": 0.99},
    "pay": {"name": "Pay", "sli": "payments the bank file accepts before cut-off", "target": 0.995},
    "audit": {"name": "Audit", "sli": "paid bills matched to the utility ledger in 24 hours", "target": 0.98},
}

# runbook: id, button label, what it does
RUNBOOKS = {
    "pay": ("failover", "Fail over to backup bank connection"),
    "capture": ("replay", "Replay the capture queue"),
}

SITES = ["Store 114", "Warehouse Reno", "Clinic North", "Store 208", "Plant 3", "Office Tulsa",
         "Store 031", "Cold storage 2", "Store 177", "Depot West", "Store 052", "Lab Annex"]
UTILITIES = ["Electric", "Gas", "Water"]
ENGINEERS = ["Priya", "Tomas", "Dana", "Kofi", "Mei"]


class Rejected(ValueError):
    pass


def _series(rng, per_hour, ratio):
    out = []
    for _ in range(slo.WINDOW_HOURS):
        total = per_hour + rng.randint(-per_hour // 10, per_hour // 10)
        bad = int(total * ratio * rng.uniform(0.4, 1.6) + rng.random())
        out.append((total, bad))
    return out


class World:
    def __init__(self):
        self.reset()

    def reset(self):
        rng = random.Random(7)
        self.series = {
            "capture": _series(rng, 400, 0.0032),
            "validate": _series(rng, 400, 0.0041),
            "pay": _series(rng, 300, 0.0016),
            "audit": _series(rng, 250, 0.0150),
        }
        # The bank connection has been failing since 04:40.
        self.series["pay"][-2:] = [(300, 51), (300, 66)]
        self.bills = []
        for i in range(12):
            stuck = i < 9
            due = NOW + timedelta(hours=[5, 7, 8, 10, 26, 29, 31, 50, 52, 75, 98, 120][i])
            amount = rng.randrange(900, 24000, 10)
            self.bills.append({
                "id": f"B-{4100 + i}", "site": SITES[i], "utility": UTILITIES[i % 3], "amount": amount,
                "late_fee": round(amount * 0.015, 2), "shutoff_risk": i in (1, 3, 7),
                "due": due.isoformat(timespec="minutes"), "stage": "pay" if stuck else "audit",
                "stuck": stuck,
            })
        self.incidents = [
            {"id": "INC-31", "stage": "pay", "title": "Bank connection rejecting payment files",
             "opened": NOW - timedelta(hours=2), "acked": NOW - timedelta(minutes=111), "resolved": None,
             "commander": None, "mitigated": False, "postmortem": None},
            self._past("INC-30", "capture", "Utility portal changed its login page", 6, 9, 190),
            self._past("INC-29", "validate", "Tariff table loaded with last year's rates", 13, 22, 140),
            self._past("INC-28", "pay", "Payment batch job ran out of memory", 21, 6, 75),
        ]
        self.pages = {"Priya": [9, 5], "Tomas": [3, 1], "Dana": [4, 0], "Kofi": [2, 1], "Mei": [3, 0]}
        self.on_call_tonight = "Priya"
        self.log = []

    @staticmethod
    def _past(ident, stage, title, days, ack_min, fix_min):
        opened = NOW - timedelta(days=days)
        return {"id": ident, "stage": stage, "title": title, "opened": opened,
                "acked": opened + timedelta(minutes=ack_min), "resolved": opened + timedelta(minutes=fix_min),
                "commander": "Dana", "mitigated": True,
                "postmortem": {"cause": title, "action": "Added a pre-flight check", "owner": "Kofi",
                               "due": (opened + timedelta(days=14)).date().isoformat()}}

    def _incident(self, ident):
        for inc in self.incidents:
            if inc["id"] == ident:
                return inc
        raise KeyError(ident)

    def _open(self, ident):
        inc = self._incident(ident)
        if inc["resolved"]:
            raise Rejected(f"{ident} is already resolved.")
        return inc

    def _note(self, text):
        self.log.insert(0, text)

    def take_command(self, ident, who):
        if who not in ENGINEERS:
            raise Rejected("Pick an engineer on the team.")
        inc = self._open(ident)
        inc["commander"] = who
        self._note(f"{who} is incident commander for {ident}.")

    def run_runbook(self, ident):
        inc = self._open(ident)
        if not inc["commander"]:
            raise Rejected("Name an incident commander before running a runbook.")
        if inc["mitigated"]:
            raise Rejected("The runbook has already run.")
        inc["mitigated"] = True
        stage = inc["stage"]
        paid = [b for b in self.bills if b["stuck"] and b["stage"] == stage]
        for b in paid:
            b["stuck"], b["stage"] = False, "audit"
        # One healthy hour after the fix.
        total = self.series[stage][-1][0]
        self.series[stage] = self.series[stage][1:] + [(total, 0)]
        self._note(f"{RUNBOOKS[stage][1]}: {len(paid)} stuck bills released.")

    def resolve(self, ident, cause, action, owner, due):
        inc = self._open(ident)
        if not inc["mitigated"]:
            raise Rejected("Bills are still stuck. Run the runbook first.")
        fields = {"root cause": cause, "follow-up action": action, "owner": owner, "due date": due}
        missing = [name for name, value in fields.items() if not value.strip()]
        if missing:
            raise Rejected("A postmortem needs: " + ", ".join(missing) + ".")
        if owner not in ENGINEERS:
            raise Rejected("The follow-up owner must be on the team.")
        inc["resolved"] = NOW
        inc["postmortem"] = {"cause": cause.strip(), "action": action.strip(), "owner": owner, "due": due}
        self._note(f"{ident} resolved. Follow-up assigned to {owner}.")

    def relieve(self, who):
        if who not in ENGINEERS or who == self.on_call_tonight:
            raise Rejected("Pick a different engineer for tonight.")
        if self.pages[who][1] >= 4:
            raise Rejected(f"{who} has had too many night pages this week.")
        self._note(f"{who} takes tonight's on-call from {self.on_call_tonight}.")
        self.on_call_tonight = who

    def view(self):
        stages = []
        for key, meta in STAGES.items():
            s = self.series[key]
            stages.append({
                "key": key, **meta,
                "availability": 1 - slo.error_ratio(s, slo.WINDOW_HOURS),
                "budget_left": slo.budget_left(s, meta["target"]),
                "burn_1h": slo.burn(s, meta["target"], 1),
                "burn_6h": slo.burn(s, meta["target"], 6),
                "alert": slo.alert(s, meta["target"]),
                "stuck": sum(b["stuck"] for b in self.bills if b["stage"] == key),
            })
        bills = []
        for b in sorted(self.bills, key=lambda b: b["due"]):
            hours = (datetime.fromisoformat(b["due"]) - NOW).total_seconds() / 3600
            bills.append({**b, "hours_left": hours, "at_risk": b["stuck"] and hours <= 48})
        risk = [b for b in bills if b["at_risk"]]
        closed = [i for i in self.incidents if i["resolved"]]

        def mean(end):
            return round(sum((i[end] - i["opened"]).total_seconds() / 60 for i in closed) / len(closed))

        incidents = []
        for i in self.incidents:
            runbook = RUNBOOKS.get(i["stage"])
            incidents.append({
                **i, "runbook": runbook[1] if runbook else None,
                **{k: i[k].isoformat(timespec="minutes") if i[k] else None
                   for k in ("opened", "acked", "resolved")},
            })
        return {
            "now": NOW.isoformat(timespec="minutes"),
            "stages": stages,
            "bills": bills,
            "risk": {"bills": len(risk), "amount": sum(b["amount"] for b in risk),
                     "late_fees": round(sum(b["late_fee"] for b in risk), 2),
                     "shutoffs": sum(b["shutoff_risk"] for b in risk)},
            "incidents": incidents,
            "mtta_min": mean("acked"), "mttr_min": mean("resolved"),
            "team": [{"name": n, "pages": p, "night": nt, "tonight": n == self.on_call_tonight,
                      "overloaded": nt >= 4} for n, (p, nt) in self.pages.items()],
            "log": self.log,
        }
