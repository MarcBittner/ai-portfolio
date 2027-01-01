"""Build a copy of the free tool with one feature taken out or put in, and run it on the sample files.

A feature is one source file, so taking it out means deleting that file from the copy. Nothing here
takes input from a visitor beyond the id of one of the ten features.
"""

import functools
import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from freeorpaid import demotoken, sample
from freeorpaid.features import BY_ID
from freeorpaid.paths import PAID, TOOL


@dataclass
class Run:
    runs: list
    findings: list


def build(site, drop=None, add=None):
    """Copy the free package into `site`; return the files removed and added."""
    shutil.copytree(TOOL / "src" / "lastgood", site / "lastgood", ignore=shutil.ignore_patterns("__pycache__"))
    removed, added = [], []
    if drop:
        (site / "lastgood" / f"{drop}.py").unlink()
        removed.append(f"lastgood/{drop}.py")
    if add:
        shutil.copy(PAID / "src" / "lastgood_team" / f"{add}.py", site / "lastgood" / f"{add}.py")
        info = site / "lastgood_moved-1.0.0.dist-info"
        info.mkdir()
        (info / "METADATA").write_text("Metadata-Version: 2.1\nName: lastgood-moved\nVersion: 1.0.0\n")
        (info / "entry_points.txt").write_text(f"[lastgood.extensions]\n{add} = lastgood.{add}:register\n")
        added.append(f"lastgood/{add}.py")
    return removed, added


def command(site, work, *args):
    # -S leaves installed packages out, so the copy in `site` is the only lastgood there is.
    done = subprocess.run(
        [sys.executable, "-S", "-B", "-m", "lastgood", *args],
        cwd=work, env={"PYTHONPATH": str(site), "USER": "visitor"}, capture_output=True, text=True,
        timeout=20, check=False,
    )
    output = (done.stdout + done.stderr).strip()
    return {"command": "lastgood " + " ".join(args), "status": done.returncode, "output": output}


def extra_commands(work, add):
    if add == "signin":
        token, keys = demotoken.make()
        (work / "token.jwt").write_text(token)
        (work / "keys.json").write_text(json.dumps(keys))
        return [("signin", "token.jwt", "--keys", "keys.json", "--issuer", demotoken.ISSUER,
                 "--audience", demotoken.AUDIENCE)]
    if add == "approvals":
        return [("approve", "orders_today.csv", "--by", "analyst", "--note", "checked")]
    if add == "report":
        return [("report",)]
    return []


def session(drop=None, add=None):
    with tempfile.TemporaryDirectory() as tmp:
        site, work = Path(tmp) / "site", Path(tmp) / "work"
        work.mkdir()
        removed, added = build(site, drop, add)
        sample.write(work)
        (work / "lastgood-rules.json").write_text(json.dumps(sample.RULES))
        steps = [("accept", "orders.csv"), ("check", "orders_today.csv")]
        if drop == "history":
            steps.append(("history",))
        steps += extra_commands(work, add)
        runs = [command(site, work, *step) for step in steps]
    findings = [line[2:] for line in runs[1]["output"].splitlines() if line.startswith("- ")]
    return Run(runs, findings), removed, added


@functools.cache
def full():
    """The tool as it is. The same files and code every time, so it is run once per start."""
    return session()[0]


def move(feature_id):
    """Run the free tool as it would be with this feature on the other side of the line."""
    f = BY_ID[feature_id]
    before = full()
    if f.side == "free":
        now, removed, added = session(drop=f.module)
    else:
        now, removed, added = session(add=f.module)
    lost = [x for x in before.findings if x not in now.findings]
    lost_changes = [x for x in lost if not x.startswith("Team rule broken")]
    ran = now.runs[1]["status"] in (0, 1)
    whole = ran and not lost_changes
    verb = "is" if len(lost) == 1 else "are"
    if not ran:
        verdict = "Not whole: nothing runs on your computer."
    elif lost_changes:
        verdict = f"Not whole: {len(lost)} of {len(before.findings)} findings {verb} gone."
    elif lost:
        verdict = f"Still whole: every change to the file is reported, but {len(lost)} rule warning is gone."
    elif removed:
        verdict = f"Still whole: all {len(before.findings)} findings are reported, but one command is gone."
    else:
        verdict = f"Still whole: all {len(before.findings)} findings are reported, and one command is added."
    return {
        "runs": now.runs, "removed": removed, "added": added, "lost": lost, "whole": whole, "verdict": verdict,
        "found_before": len(before.findings), "found_now": len(now.findings),
    }
