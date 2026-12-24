"""The shift rules: what may be done to an alert or a job, and what the night adds up to."""
from . import data


class Refused(Exception):
    pass


def clock(minutes: int) -> str:
    total = (18 * 60 + minutes) % (24 * 60)
    return f"{total // 60:02d}:{total % 60:02d}"


BY_ID = {i["id"]: i for i in data.INCIDENTS}


class Shift:
    def __init__(self):
        self.now = data.START
        self.done = {i: [] for i in BY_ID}       # finished runbook steps
        self.status = {i: "open" for i in BY_ID}  # open, resolved, escalated
        self.notes: dict[str, str] = {}
        self.restore_point = ""
        self.rerun_at: int | None = None
        self.log: list[str] = []

    def record(self, text: str):
        self.log.insert(0, f"{clock(self.now)} {text}")

    def _open(self, iid: str) -> dict:
        inc = BY_ID[iid]
        if self.status[iid] != "open":
            raise Refused(f"{iid} is already {self.status[iid]}.")
        return inc

    def steps(self, iid: str) -> list[dict]:
        book = data.RUNBOOKS.get(BY_ID[iid]["cause"])
        if not book:
            return []
        done = self.done[iid]
        return [{"kind": k, "label": label, "command": cmd, "minutes": mins,
                 "done": k in done, "result": result if k in done else ""}
                for k, label, cmd, mins, result in book["steps"]]

    def run_step(self, iid: str, kind: str, restore_point: str = "") -> dict:
        inc = self._open(iid)
        steps = self.steps(iid)
        pending = [s for s in steps if not s["done"]]
        if not pending:
            raise Refused("The procedure has no further step. Escalate with what you found.")
        if kind != pending[0]["kind"]:
            raise Refused(f"Out of order. The next step in the procedure is: {pending[0]['label']}.")
        if inc["cause"] == "deleted" and kind == "fix":
            point = next((p for p in data.RESTORE_POINTS if p["id"] == restore_point), None)
            if not point:
                raise Refused("Pick a restore point first.")
            if not point["good"]:
                raise Refused("That backup failed, so there is nothing to restore from it.")
            if not point["before"]:
                raise Refused("That backup ran after the file was deleted, so the file is not in it.")
            self.restore_point = point["label"]
        self.now += pending[0]["minutes"]
        self.done[iid].append(kind)
        self.record(f"{iid} {pending[0]['label']}")
        if kind == "recover":
            if inc["cause"] == "disk":
                self.rerun_at = self.now
            self.status[iid] = "resolved"
            self.record(f"{iid} resolved")
        return self.incident(iid)

    def rerun(self, job: str) -> str:
        """A rerun asked for from the batch board, outside the procedure."""
        if job == "PAY_SETTLE":
            raise Refused("No rerun: 4,812 payments are already committed and the job has no restart point. "
                          "A rerun would send them twice. Escalate to the payments application team.")
        if job != "GL_POST_LOAD":
            raise Refused(f"{job} has not failed, so there is nothing to rerun.")
        if self.status["INC-2"] == "resolved":
            raise Refused("GL_POST_LOAD has already been rerun.")
        if "fix" not in self.done["INC-2"]:
            raise Refused("No rerun yet: E: is still full, so the load would fail the same way. Run RB-204 first.")
        self.run_step("INC-2", "recover")
        return "GL_POST_LOAD rerun ordered."

    def escalation_note(self, iid: str, team: str) -> str:
        inc = BY_ID[iid]
        steps = [f"- {s['label']}: {s['result'] or 'done'}" for s in self.steps(iid) if s["done"]]
        return "\n".join([
            f"{inc['priority']} {iid} to {team}, {clock(self.now)} MST",
            f"{inc['server']}: {inc['title']} (raised {inc['raised']})",
            "Evidence:", *[f"  {line}" for line in inc["log"][-2:]],
            "Done so far:", *(steps or ["- nothing changed on the system"]),
            f"Needed from you: {data.CAUSES[inc['cause']].lower()}; please take ownership and confirm next action.",
        ])

    def escalate(self, iid: str, team: str) -> dict:
        inc = self._open(iid)
        if team not in data.TEAMS:
            raise Refused("Pick a team to escalate to.")
        steps = self.steps(iid)
        if steps and not steps[0]["done"]:
            raise Refused(f"Run the first check before escalating: {steps[0]['label']}.")
        if inc["cause"] in data.OWNERS and team != data.OWNERS[inc["cause"]]:
            raise Refused(f"{team} does not own {inc['server']}. The owner is {data.OWNERS[inc['cause']]}.")
        self.now += 5
        self.notes[iid] = self.escalation_note(iid, team)
        self.status[iid] = "escalated"
        self.record(f"{iid} escalated to {team}")
        return self.incident(iid)

    def incident(self, iid: str) -> dict:
        inc = BY_ID[iid]
        book = data.RUNBOOKS.get(inc["cause"])
        return {**{k: inc[k] for k in ("id", "priority", "system", "server", "title", "raised", "log")},
                "status": self.status[iid], "runbook": book["title"] if book else "",
                "steps": self.steps(iid), "note": self.notes.get(iid, ""),
                "restore_points": data.RESTORE_POINTS if inc["cause"] == "deleted" else [],
                "restore_point": self.restore_point if inc["cause"] == "deleted" else ""}

    def queue(self) -> list[dict]:
        rows = [{k: v for k, v in self.incident(i).items() if k in
                 ("id", "priority", "system", "server", "title", "raised", "status")} for i in BY_ID]
        return sorted(rows, key=lambda r: (r["status"] != "open", r["priority"], r["id"]))

    def batch(self) -> dict:
        """Forecast the month-end chain. Before the rerun, it assumes the rerun is ordered right now."""
        start = self.rerun_at if self.rerun_at is not None else self.now
        jobs, end = [], start
        for name, minutes, after in data.CHAIN:
            if not minutes:
                jobs.append({"job": name, "after": after or "", "minutes": 0, "state": "Ended OK", "ends": "00:58"})
                continue
            begin, end = end, end + minutes
            if self.rerun_at is None:
                state = "Ended not OK" if name == "GL_POST_LOAD" else "Waiting"
            else:
                state = "Ended OK" if self.now >= end else "Executing" if self.now >= begin else "Waiting"
            jobs.append({"job": name, "after": after or "", "minutes": minutes, "state": state, "ends": clock(end)})
        jobs.append({"job": "PAY_SETTLE", "after": "", "minutes": 25, "state": "Ended not OK", "ends": ""})
        return {"jobs": jobs, "sla": clock(data.SLA), "finish": clock(end), "slack": data.SLA - end,
                "rerun": self.rerun_at is not None}

    def backups(self) -> list[dict]:
        rows = [{"server": s, "state": "Completed"} for s in data.BACKUPS]
        for iid in ("INC-1", "INC-3"):
            state = "Restarted, completed" if self.status[iid] == "resolved" else "Failed"
            rows.append({"server": BY_ID[iid]["server"], "state": state})
        return rows

    def facts(self) -> dict:
        rows = self.backups()
        failed = [r for r in rows if r["state"] != "Completed"]
        restarted = [r for r in failed if r["state"] == "Restarted, completed"]
        batch = self.batch()
        count = list(self.status.values()).count
        return {"as_of": clock(self.now), "backups_scheduled": len(rows), "backups_failed": len(failed),
                "failed_backups_restarted": len(restarted),
                "restart_rate_percent": round(100 * len(restarted) / len(failed)),
                "incidents": len(BY_ID), "resolved": count("resolved"), "escalated": count("escalated"),
                "open": count("open"), "batch_finish": batch["finish"], "batch_sla": batch["sla"],
                "batch_slack_minutes": batch["slack"], "batch_rerun_ordered": batch["rerun"]}

    def report(self) -> dict:
        facts = self.facts()
        trend = [{"night": n, "incidents": i, "backups_failed": f} for n, i, f in data.PAST_NIGHTS]
        trend.append({"night": "Tonight", "incidents": facts["incidents"], "backups_failed": facts["backups_failed"]})
        open_items = [f"{r['id']} {r['priority']} {r['server']}: {r['title']}"
                      for r in self.queue() if r["status"] != "resolved"]
        return {"facts": facts, "trend": trend, "open_items": open_items, "activity": self.log}

    def plain_note(self) -> str:
        f = self.facts()
        verdict = "inside" if f["batch_slack_minutes"] >= 0 else "past"
        when = "forecast" if f["batch_rerun_ordered"] else "if rerun now"
        return (f"As of {f['as_of']} MST: {f['backups_failed']} of {f['backups_scheduled']} backups failed, "
                f"{f['failed_backups_restarted']} restarted and completed. {f['resolved']} incidents resolved, "
                f"{f['escalated']} escalated, {f['open']} open. Month-end batch ends {f['batch_finish']} "
                f"({when}), {verdict} the {f['batch_sla']} deadline.")
