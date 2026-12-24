"""Readiness is always computed from the records, never stored."""

from datetime import timedelta

from . import seed

GO_LIVE_WINDOW_DAYS = 14


class Refused(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


def auth_problem(procedure):
    """Why this procedure would be done or billed without a usable authorization, or None."""
    auth = procedure["auth"]
    if auth is None:
        return "missing", "No authorization on file"
    if auth["code"] != procedure["code"]:
        return "wrong_code", f"Authorization {auth['number']} is for {auth['code']}, not {procedure['code']}"
    if auth["expires"] < procedure["date"]:
        return "expires", f"Authorization {auth['number']} expires {auth['expires']:%b %d}, before the procedure"
    if not auth["carried"]:
        return "not_carried", f"Authorization {auth['number']} is in the old EMR only"
    return None


def in_window(procedure):
    start = seed.WAVES[int(procedure["wave"])]
    return start <= procedure["date"] < start + timedelta(days=GO_LIVE_WINDOW_DAYS)


class Desk:
    def __init__(self):
        self.reset()

    def reset(self):
        self.data = seed.build()

    def clinic(self, clinic_id):
        try:
            return self.data["clinics"][clinic_id]
        except KeyError:
            raise Refused("No such clinic", 404) from None

    def procedures(self, clinic):
        rows = [p for p in self.data["procedures"].values() if p["clinic"] == clinic["id"]]
        return sorted(rows, key=lambda p: (p["date"], p["id"]))

    def auth_risks(self, clinic):
        risks = []
        for p in self.procedures(clinic):
            problem = auth_problem(p)
            if problem and in_window({**p, "wave": clinic["wave"]}):
                risks.append((p, problem))
        return risks

    def blockers(self, clinic):
        out = []
        risks = self.auth_risks(clinic)
        if risks:
            out.append(f"{len(risks)} procedure(s) without a usable authorization")
        short = [k for k in clinic["legacy"] if clinic["loaded"][k] != clinic["legacy"][k]]
        if short:
            out.append(f"Migration counts differ: {', '.join(seed.RECORD_KINDS[k].lower() for k in short)}")
        failed = [k for k, ok in clinic["tests"].items() if not ok]
        if failed:
            out.append(f"{len(failed)} workflow test(s) failing")
        if clinic["untrained"]:
            out.append(f"{len(clinic['untrained'])} provider(s) not trained")
        drift = [k for k, w in clinic["workflows"].items() if w["practice"] != seed.STANDARD[k] and not w["exception"]]
        if drift:
            out.append(f"{len(drift)} unapproved workflow variation(s)")
        return out

    def summary(self):
        clinics = []
        for c in self.data["clinics"].values():
            risks = self.auth_risks(c)
            clinics.append({
                "id": c["id"],
                "name": c["name"],
                "wave": c["wave"],
                "go_live": seed.WAVES[c["wave"]].isoformat(),
                "status": "Live" if c["live"] else ("Ready" if not self.blockers(c) else "Not ready"),
                "blockers": [] if c["live"] else self.blockers(c),
                "at_risk": 0 if c["live"] else len(risks),
            })
        return {
            "clinics": clinics,
            "totals": {
                "clinics": len(clinics),
                "ready": sum(c["status"] == "Ready" for c in clinics),
                "live": sum(c["status"] == "Live" for c in clinics),
                "at_risk": sum(c["at_risk"] for c in clinics),
            },
            "log": self.data["log"][-12:][::-1],
        }

    def detail(self, clinic_id):
        c = self.clinic(clinic_id)
        procedures = []
        for p in self.procedures(c):
            problem = auth_problem(p)
            procedures.append({
                "id": p["id"],
                "patient": p["patient"],
                "procedure": f"{seed.PROCEDURES[p['code']]} ({p['code']})",
                "date": p["date"].isoformat(),
                "problem": problem[0] if problem else None,
                "note": problem[1] if problem else f"{p['auth']['number']} carried over and valid",
                "blocks": bool(problem) and in_window({**p, "wave": c["wave"]}),
                "moved": p["moved"],
            })
        return {
            "id": c["id"],
            "name": c["name"],
            "wave": c["wave"],
            "go_live": seed.WAVES[c["wave"]].isoformat(),
            "live": c["live"],
            "blockers": [] if c["live"] else self.blockers(c),
            "procedures": procedures,
            "records": [
                {"kind": k, "name": seed.RECORD_KINDS[k], "legacy": c["legacy"][k], "loaded": c["loaded"][k]}
                for k in c["legacy"]
            ],
            "tests": [{"id": k, "name": seed.TEST_SCRIPTS[k], "passed": ok} for k, ok in c["tests"].items()],
            "untrained": c["untrained"],
            "workflows": [
                {
                    "step": k,
                    "name": seed.STEP_NAMES[k],
                    "standard": seed.STANDARD[k],
                    "practice": w["practice"],
                    "differs": w["practice"] != seed.STANDARD[k],
                    "exception": w["exception"],
                }
                for k, w in c["workflows"].items()
            ],
            "retire": self.retirement(c),
        }

    def retirement(self, clinic):
        if not clinic["live"]:
            return []
        return [
            "Archive signed notes and ultrasound images before the old EMR goes read-only",
            "Work open claims to zero in the old EMR for 90 days",
            "Send the old vendor the termination notice and ask for the full data export",
        ]

    def record(self, clinic, text):
        self.data["log"].append(f"{clinic['name']}: {text}")

    def act(self, clinic_id, action, target="", reason=""):
        c = self.clinic(clinic_id)
        if c["live"]:
            raise Refused(f"{c['name']} is already live")
        handler = getattr(self, f"_{action.replace('-', '_')}", None)
        if handler is None:
            raise Refused("Unknown action", 404)
        self.record(c, handler(c, target, reason.strip()))
        return self.detail(clinic_id)

    def _procedure(self, clinic, target):
        p = self.data["procedures"].get(target)
        if not p or p["clinic"] != clinic["id"]:
            raise Refused("No such procedure at this clinic", 404)
        if not auth_problem(p):
            raise Refused("This procedure already has a usable authorization")
        return p

    def _copy_auth(self, c, target, _):
        p = self._procedure(c, target)
        if auth_problem(p)[0] != "not_carried":
            raise Refused("Copying only works when a valid authorization exists in the old EMR")
        p["auth"]["carried"] = True
        return f"copied {p['auth']['number']} for {p['patient']} into the new EMR"

    def _record_approval(self, c, target, reason):
        p = self._procedure(c, target)
        if len(reason) < 4:
            raise Refused("Enter the payer's approval number", 422)
        p["auth"] = {"number": reason[:30], "code": p["code"], "expires": p["date"] + timedelta(days=60),
                     "carried": True}
        return f"recorded payer approval {reason[:30]} for {p['patient']}"

    def _reschedule(self, c, target, _):
        p = self._procedure(c, target)
        if not in_window({**p, "wave": c["wave"]}):
            raise Refused("This procedure is already outside the go-live window")
        p["date"] = seed.WAVES[c["wave"]] + timedelta(days=GO_LIVE_WINDOW_DAYS + 14)
        p["moved"] = True
        return f"moved {p['patient']} to {p['date']:%b %d}; authorization still to be fixed"

    def _reload(self, c, target, _):
        if target not in c["legacy"]:
            raise Refused("No such record type", 404)
        c["loaded"][target] = c["legacy"][target]
        return f"reloaded {seed.RECORD_KINDS[target].lower()} and counts match"

    def _retest(self, c, target, _):
        if target not in c["tests"]:
            raise Refused("No such test", 404)
        if target == "ultrasound" and c["workflows"]["ultrasound"]["practice"] != seed.STANDARD["ultrasound"]:
            raise Refused("This test fails while the clinic writes free-text reflux notes. Use the standard template.")
        c["tests"][target] = True
        return f"test passed: {seed.TEST_SCRIPTS[target]}"

    def _train(self, c, target, _):
        if target not in c["untrained"]:
            raise Refused("That provider has no training outstanding", 404)
        c["untrained"].remove(target)
        return f"recorded training for {target}"

    def _adopt_standard(self, c, target, _):
        if target not in c["workflows"]:
            raise Refused("No such workflow step", 404)
        c["workflows"][target] = {"practice": seed.STANDARD[target], "exception": None}
        return f"{seed.STEP_NAMES[target].lower()} moved to the standard"

    def _approve_exception(self, c, target, reason):
        if target not in c["workflows"]:
            raise Refused("No such workflow step", 404)
        if len(reason) < 10:
            raise Refused("Give a reason of at least 10 characters for the exception", 422)
        if target == "ultrasound":
            raise Refused("Reflux findings must be structured: payers read them on every authorization")
        c["workflows"][target]["exception"] = reason[:200]
        return f"approved local exception for {seed.STEP_NAMES[target].lower()}: {reason[:200]}"

    def go_live(self, clinic_id):
        c = self.clinic(clinic_id)
        if c["live"]:
            raise Refused(f"{c['name']} is already live")
        blockers = self.blockers(c)
        if blockers:
            raise Refused(f"{c['name']} cannot go live: {'; '.join(blockers)}")
        c["live"] = True
        self.record(c, "went live; old EMR wind-down started")
        return self.detail(clinic_id)
