"""One press: copy the restored database, make the visitor's one change, run cutover-check.sh, say what it found.

Every sentence is built from the script's lines; no text is stored per choice.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from . import data
from .farm import Farm
from .sqlrun import connect, query

SCRIPT = Path(__file__).resolve().parent / "cutover-check.sh"
CHECKS = ("records", "jobs", "servers", "connections")
CHOICES = {
    "A": (data.OLD_HOST, "The old server, as it came with the copy"),
    "B": (data.NEW1_HOST, "New server 1, directly"),
    "C": (data.SHARED_HOST, "The shared address in front of both new servers"),
}
SERVER_NAMES = {"old": "old gateway", "new1": "new gateway 1", "new2": "new gateway 2"}
LOG_CAP = 500_000


class Busy(Exception):
    pass


def day(value: str, weekday: bool = True) -> str:
    date = dt.date.fromisoformat(value[:10])
    text = f"{date:%B} {date.day}"
    return f"{date:%A}, {text}" if weekday else text


def join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def in_sentence(name: str) -> str:
    """'Bank' reads as 'the bank'; 'Time clocks' as 'the time clocks'."""
    return "the " + name[0].lower() + name[1:]


def capital(text: str) -> str:
    return text[0].upper() + text[1:]


class Env:
    def __init__(self, folder: Path | str, seed: int = 7, farm: Farm | None = None):
        self.folder = Path(folder)
        # A leftover from before a restart must not be read as data.
        shutil.rmtree(self.folder, ignore_errors=True)
        self.folder.mkdir(parents=True)
        self.seed = seed
        self.old, self.new = data.build(self.folder / "base", seed)
        self.farm = farm or Farm(self.folder)
        self._one_at_a_time = threading.Lock()
        self._number = 100000

    def close(self):
        self.farm.close()

    def run(self, choice: str, *, change=None, before_copy=None, added=data.ADDED_SINCE_COPY, settings=None,
            step_limit: float = 1.0, total_limit: float = 10.0, die_while_stopped: bool = False) -> dict:
        host, _ = CHOICES[choice]
        settings = settings or {}
        with tempfile.TemporaryDirectory(dir=self.folder) as run_folder:
            run_folder = Path(run_folder)
            if before_copy or added != data.ADDED_SINCE_COPY:
                old, new = data.build(run_folder, self.seed, before_copy, added)
            else:
                old, new = run_folder / "old.db", run_folder / "new.db"
                shutil.copy(self.old, old)
                shutil.copy(self.new, new)
            db = connect(new)
            db.execute(query("set_outside_gateway.sql"), {"url": data.gateway_url(host)})
            db.close()
            if change:
                change(old, new)
            if not self._one_at_a_time.acquire(timeout=20):
                raise Busy
            try:
                if any(p.stat().st_size > LOG_CAP for p in self.farm.logs.glob("*.log")):
                    self.farm.clear_logs()
                self.farm.delay = dict(settings.get("delay", {}))
                self.farm.refuses_new = set(settings.get("refuses_new", ()))
                lines, code = self._script(old, new, step_limit, total_limit, die_while_stopped)
            finally:
                self.farm.delay, self.farm.refuses_new = {}, set()
                self.farm.restore()
                self._one_at_a_time.release()
        return describe(choice, lines, code)

    def _script(self, old, new, step_limit, total_limit, die_while_stopped):
        first = self._number
        self._number += 100
        args = ["bash", str(SCRIPT), "--old", str(old), "--new", str(new), "--hosts", str(self.farm.hosts_file),
                "--logs", str(self.farm.logs), "--control", self.farm.control_url, "--first-number", str(first),
                "--limit", str(step_limit)]
        if die_while_stopped:
            args.append("--die-while-stopped")
        environment = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHON": sys.executable, "LC_ALL": "C.UTF-8"}
        # A Python that is not in the system folders cannot start without its library path.
        environment |= {k: v for k, v in os.environ.items() if k == "LD_LIBRARY_PATH"}
        process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=environment,
                                   start_new_session=True)
        try:
            out, err = process.communicate(timeout=total_limit)
            code = process.returncode
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            out, err = process.communicate()
            code = None
        if err:
            print(err[-2000:], file=sys.stderr)
        lines = []
        for line in out.splitlines():
            try:
                lines.append(json.loads(line))
            except ValueError:
                pass  # cut off when the script was killed
        return lines, code


def describe(choice: str, lines: list[dict], code: int | None) -> dict:
    found = {line["check"]: line for line in lines}
    checks = {}
    for name in CHECKS:
        line = found.get(name, {"status": "unknown", "data": {}})
        checks[name] = {"status": line["status"], **line["data"]}
    payment = (checks["jobs"].get("payment") or [{}])[0].get("runs_at")
    reasons, open_points, run_sheet = [], [], None
    described = {"jobs": _jobs, "connections": _connections, "records": _records, "servers": _servers}
    for name, describe_check in described.items():
        check = checks[name]
        if check["status"] == "unknown":
            check["summary"] = f"The {name} check could not be checked in time, so it does not count as good."
            reasons.insert(0, check["summary"])
            continue
        check["summary"], problem = describe_check(check, payment)
        if check["status"] == "bad":
            reasons.append(problem)
        elif check["status"] == "open":
            open_points.append(problem)
    connections = checks["connections"]
    if connections["status"] == "open":
        run_sheet = (f"Before the switch: set the address of the gateway for partners outside to "
                     f"{data.gateway_url(data.SHARED_HOST)} (the shared address), then check again.")
    # The script's own exit code has the last word: no verdict line, no green light.
    verdict = {0: "GO", 1: "GO_OPEN"}.get(code, "NO_GO")
    if verdict != "NO_GO" and (reasons or found.get("verdict", {}).get("result") != verdict):
        verdict = "NO_GO"
    if verdict == "NO_GO":
        reason = reasons[0] if reasons else "The check could not be checked to the end, so it is not a green light."
    elif verdict == "GO_OPEN":
        reason = " ".join(open_points)
    else:
        reason = _all_good(connections)
    first_round = [m for m in connections.get("messages", []) if m["stopped"] is None]
    return {
        "choice": choice,
        "verdict": verdict,
        "headline": {"GO": "GO", "GO_OPEN": "GO WITH ONE OPEN POINT", "NO_GO": "NO-GO"}[verdict],
        "reason": reason,
        "more_reasons": max(0, len(reasons) - 1),
        "run_sheet": run_sheet,
        "exit_code": code,
        "ping_said_success": bool(first_round) and all(m["answer"] == "Success" for m in first_round),
        "checks": checks,
    }


def _records(check, _payment):
    bad = [t for t in check["list"] if not t["same"]]
    text = (f"{check['matching']} of {check['tables']} tables match the list made with the copy, "
            f"{check['rows']:,} rows. {check['added']:,} rows were added since; the final copy tonight brings them.")
    if not bad:
        return text, None
    first = bad[0]
    if first["found"] is None:
        what = "is missing on the new side"
    elif first["found"] != first["listed"]:
        what = f"has {first['found']:,} rows where the copy list says {first['listed']:,}"
    else:
        what = "has the right number of rows but different content"
    more = f" {len(bad) - 1} more tables differ." if len(bad) > 1 else ""
    return text, f"{first['table']} {what}.{more}"


def _jobs(check, _payment):
    text = f"{check['waiting']} jobs are waiting. "
    bad = [j for j in check["list"] if j["problem"]]
    if not bad:
        if not check["waiting"]:
            return "No waiting job was found in the list.", "The list of waiting jobs is empty."
        return text + "Each one is held on one side and set to run on the other, on a server that exists.", None
    job = bad[0]
    problem = {
        "runs_twice": f"{job['job']} is set to run on both sides: its work would be done twice.",
        "runs_never": f"{job['job']} is held on both sides: no side would run it.",
        "server_gone": f"{job['job']} names job server {job['server']}, which does not exist on the new side.",
    }[job["problem"]]
    if len(bad) > 1:
        problem += f" {len(bad) - 1} more jobs have a fault."
    return text + problem, problem


def _servers(check, _payment):
    roles = check["roles"]
    bad = [r for r in roles if r["places"] < 2 or r["fault_domains"] < 2 or (r["role"] == "database" and r["db_roles"] < 2)]
    if not bad:
        return (f"All {len(roles)} roles of the old system have two places on the new one, in different fault domains "
                "(groups of hardware that do not fail together)."), None
    role = bad[0]
    if role["places"] < 2:
        what = f"The new side has {role['places']} {role['role']} server; it needs two."
    elif role["fault_domains"] < 2:
        what = f"The new {role['role']} servers share one fault domain (a group of hardware that fails together)."
    else:
        what = "The new database has no first and standby pair."
    return what, what


def _connections(check, payment):
    messages = check["messages"]
    for m in messages:
        m["seen_by"] = [SERVER_NAMES[k] for k in ("old", "new1", "new2") if m[k]]
        m["stopped"] = m["stopped"] or None
    first = [m for m in messages if m["stopped"] is None]
    faults = [m for m in first if m["result"] != "ok"]
    check["systems"], check["bad_systems"] = len(first), len(faults)
    if faults:
        text = _fault(faults, first, payment)
        return text, text
    ok = {m["node"] for m in first}
    lost = {}
    for m in messages:
        if m["stopped"] and m["node"] in ok and m["result"] != "ok":
            lost.setdefault(m["stopped"], []).append(m["name"])
    if lost:
        parts = []
        for server, names in lost.items():
            if names == ["Bank"]:
                parts.append(f"If new server {server[-1]} stops, payment files stop too.")
            else:
                systems = join([in_sentence(n) for n in names])
                parts.append(f"If new server {server[-1]} stops, messages to {systems} stop too.")
        text = " ".join(parts)
        return f"All {_word(len(first))} test messages arrived through the new servers. {text}", text
    return (f"All {_word(len(first))} test messages arrived once, through the new servers, "
            "also with new server 1 or new server 2 stopped."), None


def _fault(faults, first, payment):
    kind = faults[0]["result"]
    names = [in_sentence(m["name"]) for m in faults if m["result"] == kind]
    if kind == "old_server":
        answered = all(m["answer"] == "Success" for m in first)
        lead = f"All {_word(len(first))} test messages were answered. " if answered else ""
        who = f"The one to {names[0]} was" if len(names) == 1 else f"The ones to {join(names)} were"
        text = (f"{lead}{who} answered through the old server. That server is switched off on "
                f"{day(data.SWITCH_OFF_DAY).split(',')[0]}")
        if payment and any(m["node"] == "BW_BANK" for m in faults if m["result"] == kind):
            return text + f"; the next payment file goes out on {day(payment)}."
        return text + "."
    if kind == "twice":
        return (f"The test message to {join(names)} arrived twice: two active routes send it. "
                "Real messages would go out twice.")
    if kind == "refused":
        return f"{capital(join(names))} refused the test message from the new servers."
    if kind == "wrong_path":
        return f"The test message to {join(names)} did not pass through a new gateway."
    return f"{capital(join(names))} did not answer the test message."


def _word(number):
    words = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
    return words[number] if number < len(words) else str(number)


def _all_good(connections):
    bank = next((m for m in connections.get("messages", []) if m["node"] == "BW_BANK" and m["stopped"] == "new1"), None)
    through = f"; with new server 1 stopped it arrived through {bank['seen_by'][0]}" if bank and bank["seen_by"] else ""
    return f"All four checks are good. The bank got the test message through the new servers{through}."
