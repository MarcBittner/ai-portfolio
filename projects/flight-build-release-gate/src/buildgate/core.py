import copy
import json
import re
from datetime import UTC, datetime
from pathlib import Path

SEED = json.loads((Path(__file__).parent / "programs.json").read_text())

CAUSES = [
    (r"acquisition timeout", ("Link did not reacquire inside the time limit after a fade. "
                              "Check the receiver's reacquisition loop and the limit in the test.")),
    (r"undefined reference|cannot find -l", "Link error. A library or object is missing from the build."),
    (r"timing.*(violat|fail)", "FPGA timing not met. Check the failing path before changing constraints."),
    (r"assert", "A test assertion failed. Start at the first failing test."),
    (r"no space|overflow", "The image or a partition is full."),
]


class Refused(Exception):
    pass


def diagnose(log: str) -> dict | None:
    for number, line in enumerate(log.splitlines(), 1):
        if "ERROR" in line:
            cause = next((text for pattern, text in CAUSES if re.search(pattern, line, re.IGNORECASE)),
                         "No known pattern. Read the log from this line.")
            return {"line": number, "text": line, "cause": cause}
    return None


def drift(program: dict) -> list[dict]:
    return [{"item": k, "declared": v, "actual": program["bench"].get(k)}
            for k, v in program["declared"].items() if program["bench"].get(k) != v]


def checks(program: dict) -> list[dict]:
    failed = [s["name"] for s in program["stages"] if not s["ok"]]
    differs = drift(program)
    tests = program["bench_tests"]
    stale = program.get("bench_stale", False)
    bench_detail = (f"{tests['passed']}/{tests['total']} passed"
                    + (", but run before the bench was changed: run them again" if stale else ""))
    if differs:
        config = "; ".join(f"{d['item']} is {d['actual']}, declared {d['declared']}" for d in differs)
        bench_detail += ", on a bench that does not match the declared configuration"
    else:
        config = "Bench matches the declared configuration"
    return [
        {"name": "Pipeline stages", "ok": not failed,
         "detail": "Failed: " + ", ".join(failed) if failed else "All stages passed"},
        {"name": "Bench configuration", "ok": not differs, "detail": config},
        {"name": "Bench test evidence", "ok": tests["passed"] == tests["total"] and not differs and not stale,
         "detail": bench_detail},
        {"name": "Flash memory budget", "ok": program["flash_used_mb"] <= program["flash_budget_mb"],
         "detail": f"{program['flash_used_mb']} of {program['flash_budget_mb']} MB"},
        {"name": "FPGA timing slack", "ok": program["timing_slack_ns"] > 0,
         "detail": f"{program['timing_slack_ns']} ns"},
        {"name": "Rollback image", "ok": bool(program["flight_version"]),
         "detail": f"{program['flight_version']} kept" if program["flight_version"] else "None"},
    ]


class Board:
    def __init__(self):
        self.reset()

    def reset(self):
        self.programs = {p["id"]: copy.deepcopy(p) for p in SEED}
        self.record: list[dict] = []

    def get(self, pid: str) -> dict:
        return self.programs[pid]

    def view(self, pid: str) -> dict:
        p = copy.deepcopy(self.get(pid))
        result = checks(p)
        released = p["flight_version"] == p["build"]
        blockers = [c["name"] for c in result if not c["ok"]]
        p.update(
            checks=result,
            drift=drift(p),
            released=released,
            blockers=blockers,
            verdict="On flight unit" if released else ("Blocked" if blockers else "Ready"),
            record=[e for e in self.record if e["program"] == pid],
        )
        for s in p["stages"]:
            s["diagnosis"] = None if s["ok"] else diagnose(s["log"])
        return p

    def _log(self, pid: str, action: str, who: str, note: str):
        self.record.append({"program": pid, "action": action, "who": who, "note": note,
                            "at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")})
        del self.record[:-200]

    def reapply_config(self, pid: str):
        p = self.get(pid)
        changed = drift(p)
        if not changed:
            raise Refused("The bench already matches the declared configuration.")
        p["bench"] = dict(p["declared"])
        p["bench_stale"] = True
        self._log(pid, "Bench configuration reapplied", "pipeline", ", ".join(d["item"] for d in changed))

    def run_bench(self, pid: str):
        p = self.get(pid)
        if drift(p):
            raise Refused("Fix the bench configuration first. Results from a drifted bench do not count.")
        stage = p["stages"][-1]
        p["bench_stale"] = False
        note = f"{p['bench_tests']['passed']}/{p['bench_tests']['total']} on build {p['build']}"
        self._log(pid, "Bench tests run" if stage["ok"] else "Bench tests run, still failing", "pipeline", note)

    def promote(self, pid: str, approver: str):
        p = self.get(pid)
        view = self.view(pid)
        if view["released"]:
            raise Refused(f"Build {p['build']} is already on the flight unit.")
        if view["blockers"]:
            raise Refused("Blocked by: " + ", ".join(view["blockers"]) + ".")
        if not approver.strip():
            raise Refused("A release needs a named approver.")
        p["previous_version"], p["flight_version"] = p["flight_version"], p["build"]
        self._log(pid, f"Promoted {p['build']} to flight unit", approver.strip(), "all checks passed")

    def rollback(self, pid: str, approver: str, reason: str):
        p = self.get(pid)
        if not p["previous_version"]:
            raise Refused("No earlier image to return to.")
        if not approver.strip() or not reason.strip():
            raise Refused("A rollback needs a named approver and a reason.")
        old = p["flight_version"]
        p["flight_version"], p["previous_version"] = p["previous_version"], None
        self._log(pid, f"Rolled flight unit back from {old} to {p['flight_version']}", approver.strip(), reason.strip())

    def release_record(self, pid: str) -> str:
        v = self.view(pid)
        lines = [f"# Release record: {v['name']}, build {v['build']}", "",
                 f"Verdict: {v['verdict']}", f"Flight unit: {v['flight_version']}", "", "## Gate checks", ""]
        lines += [f"- {'PASS' if c['ok'] else 'FAIL'} {c['name']}: {c['detail']}" for c in v["checks"]]
        lines += ["", "## History", ""]
        lines += [f"- {e['at']} {e['action']} ({e['who']}): {e['note']}" for e in v["record"]] or ["- No actions yet"]
        return "\n".join(lines) + "\n"
