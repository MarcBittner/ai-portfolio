import re
import statistics
import threading
from pathlib import Path

import duckdb

from . import seed

HERE = Path(__file__).parent
CREDIT_USD = 3.0
QUERIES = {
    name: sql.strip().rstrip(";")
    for name, sql in re.findall(r"-- name: (\w+)\n(.*?)(?=\n-- name:|\Z)", (HERE / "queries.sql").read_text(), re.DOTALL)
}


class Refused(Exception):
    pass


class Desk:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.con = duckdb.connect(":memory:", config={"memory_limit": "128MB", "threads": 1})
            self.con.execute((HERE / "schema.sql").read_text())
            seed.load(self.con)

    def rows(self, sql, args=()):
        with self.lock:
            cur = self.con.execute(sql, list(args))
            names = [d[0] for d in cur.description]
            return [dict(zip(names, r)) for r in cur.fetchall()]

    def query(self, name):
        return self.rows(QUERIES[name])

    def log(self, action, statement):
        self.con.execute("INSERT INTO audit SELECT count(*) + 1, ?, ? FROM audit", [action, statement])

    def audit(self):
        return self.rows("SELECT * FROM audit ORDER BY n DESC")

    def decide(self, request_id, decision, approved_by=""):
        with self.lock:
            req = next((r for r in self.query("queue") if r["id"] == request_id), None)
            if not req:
                raise KeyError(request_id)
            if req["status"] != "open":
                raise Refused(f"{request_id} is already {req['status']}.")
            if decision == "grant":
                if req["rule"] == "not_listed":
                    raise Refused(f"The access matrix does not allow {req['role']} for {req['team']}. "
                                  "Decline it, or change the matrix first.")
                if req["rule"] == "approval" and approved_by.strip() != req["approver"]:
                    raise Refused(f"This role needs approval from: {req['approver']}.")
                statement = provision(req["tool"], req["role"], req["login"])
                self.con.execute("INSERT INTO grants VALUES (?,?,?,DATE '2026-12-01')",
                                 [req["login"], req["tool"], req["role"]])
                status, hours = "granted", 1.0
                note = statement
            elif decision == "decline":
                status, hours = "declined", 1.0
                note = (f"{req['team']} is not listed for {req['role']} in the access matrix. "
                        "Ask for the closest listed role, or post the slow query for help.")
                statement = "no change made"
            elif decision == "engineering":
                status, hours = "sent to Engineering", None
                note = f"Handoff: {req['name']} asks for {req['tool']} {req['role']}. Reason given: {req['why']}."
                statement = "no change made"
            else:
                raise Refused("Unknown decision.")
            self.con.execute("UPDATE requests SET status=?, note=?, hours=? WHERE id=?",
                             [status, note, hours, request_id])
            self.log(f"{request_id} {status}", statement)
            return {"status": status, "note": note}

    def revoke(self, login, tool, role):
        with self.lock:
            hit = [d for d in self.query("drift") if (d["login"], d["tool"], d["role"]) == (login, tool, role)]
            if not hit:
                raise Refused("That grant is not on the review list.")
            self.con.execute("DELETE FROM grants WHERE login=? AND tool=? AND role=?", [login, tool, role])
            statement = deprovision(tool, role, login)
            self.log(f"removed {role} from {login}", statement)
            return {"statement": statement}

    def costs(self):
        teams = self.query("attribution")
        for t in teams:
            t["change_pct"] = round(100 * (t["nov"] - t["oct"]) / t["oct"])
            t["nov_usd"] = round(t["nov"] * CREDIT_USD)
            t["flag"] = ("needs an owner" if t["team"] == "Unattributed"
                         else "spike" if t["change_pct"] >= 25 else "")
        total = sum(t["nov"] for t in teams)
        unattributed = sum(t["nov"] for t in teams if t["team"] == "Unattributed")
        return {"teams": teams, "warehouses": self.query("warehouses"), "licenses": self.query("licenses"),
                "credit_usd": CREDIT_USD, "total_nov": total,
                "unattributed_pct": round(100 * unattributed / total)}

    def cost_note(self):
        c = self.costs()
        lines = [(f"Monthly cost review, November 2026: {c['total_nov']:.0f} Snowflake credits "
                 f"(about ${c['total_nov'] * c['credit_usd']:,.0f} at ${c['credit_usd']:.0f} a credit).")]
        for t in c["teams"]:
            if t["flag"] == "spike":
                lines.append(f"Ask the {t['team']} lead: credits went {t['oct']:.0f} to {t['nov']:.0f} "
                             f"({t['change_pct']:+d}%). What changed, and is it expected to continue?")
        lines.append(f"{c['unattributed_pct']}% of credits have no owner (untagged queries on the shared warehouse). "
                     "Action: require a team query tag there.")
        for lic in c["licenses"]:
            if lic["flag"] == "under-used":
                lines.append(f"{lic['tool']}: {lic['idle']} of {lic['seats']} seats idle "
                             f"(${lic['idle_usd_month']:,.0f} a month). Reclaim before renewal on {lic['renews']}.")
            elif lic["flag"] == "nearly full":
                lines.append(f"{lic['tool']}: {lic['active_30d']} of {lic['seats']} seats in use. "
                             "New requests will wait; raise with the vendor.")
        return "\n".join(lines)

    def act(self, incident_id, action):
        with self.lock:
            inc = next((i for i in self.query("triage") if i["id"] == incident_id), None)
            if not inc:
                raise KeyError(incident_id)
            if inc["status"] != "open":
                raise Refused(f"{incident_id} is already {inc['status']}.")
            if action == "restart":
                if not inc["runbook"]:
                    raise Refused("No runbook matches this error, so do not restart it. Escalate.")
                if not inc["safe_to_restart"]:
                    raise Refused(f"{inc['runbook']} says a restart will not fix this. Escalate to Engineering.")
                status, note = "restarted", f"Followed {inc['runbook']}. Job restarted."
            elif action == "escalate":
                status = "escalated"
                steps = inc["steps"].replace("\n", "; ") if inc["runbook"] else "none, no runbook matches"
                note = (f"To Engineering: {inc['system']} job '{inc['job']}' failed at {inc['failed_at']}.\n"
                        f"Error: {inc['error']}\nRunbook: {inc['runbook'] or 'none'}. Steps: {steps}.")
            elif action == "runbook":
                if inc["runbook"]:
                    raise Refused(f"{inc['runbook']} already covers this error.")
                n = self.rows("SELECT count(*) AS n FROM runbooks")[0]["n"]
                rid = f"RB-{n + 1:02d}"
                self.con.execute("INSERT INTO runbooks VALUES (?,?,?,false,?)", [
                    rid, f"Draft: {inc['job']} failure", re.escape(inc["error"]),
                    ("Capture the full job log\nDo not restart until the cause is known\n"
                    "Escalate to Engineering with the log")])
                self.log(f"drafted {rid}", "no change made")
                return {"status": "open", "note": f"{rid} drafted. Review it before anyone relies on it."}
            else:
                raise Refused("Unknown action.")
            self.con.execute("UPDATE incidents SET status=?, note=? WHERE id=?", [status, note, incident_id])
            self.log(f"{incident_id} {status}", "job restart" if status == "restarted" else "no change made")
            return {"status": status, "note": note}

    def adoption(self):
        reqs = self.rows("SELECT status, hours FROM requests")
        closed = [r["hours"] for r in reqs if r["hours"] is not None]
        triage = self.query("triage")
        docs = self.rows("SELECT * FROM doc_searches ORDER BY tickets DESC")
        weeks = {}
        for r in self.rows("SELECT tool, week, active_users FROM usage_weeks ORDER BY tool, week"):
            weeks.setdefault(r["tool"], []).append(r["active_users"])
        searches = sum(d["searches"] for d in docs)
        m = {
            "access_requests": len(reqs),
            "open_requests": sum(r["status"] == "open" for r in reqs),
            "median_hours": statistics.median(closed),
            "self_served_pct": round(100 * (searches - sum(d["tickets"] for d in docs)) / searches),
            "runbook_coverage_pct": round(100 * sum(bool(i["runbook"]) and not i["title"].startswith("Draft:") for i in triage) / len(triage)),
            "open_incidents": sum(i["status"] == "open" for i in triage),
        }
        gaps = [d["topic"] for d in docs if not d["has_guide"]]
        trend = "; ".join(f"{t} {s[0]} to {s[-1]}" for t, s in weeks.items())
        report = (
            "Data platform health and adoption, week of 1 December 2026\n"
            f"Access: {m['access_requests']} requests, {m['open_requests']} open, median {m['median_hours']:g} hours "
            "to close.\n"
            f"Weekly active users, four weeks: {trend}.\n"
            f"Self-serve: {m['self_served_pct']}% of documentation searches ended without a ticket.\n"
            f"Runbooks cover {m['runbook_coverage_pct']}% of current job failures; "
            f"{m['open_incidents']} still open.\n"
            f"Friction to raise with the Infrastructure Product Manager, guides missing for: {'; '.join(gaps)}")
        return {"metrics": m, "usage": weeks, "docs": docs, "report": report}


def provision(tool, role, login):
    if tool == "Snowflake":
        return f'GRANT ROLE {role} TO USER "{login.upper()}";'
    return f"{tool} admin: add {login} as {role}"


def deprovision(tool, role, login):
    if tool == "Snowflake":
        return f'REVOKE ROLE {role} FROM USER "{login.upper()}";'
    return f"{tool} admin: remove {role} from {login}"
