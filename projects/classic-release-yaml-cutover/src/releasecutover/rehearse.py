"""Plays the same situations through the classic release and through the YAML as written, and compares.

The YAML side reads the text itself, not what the converter meant to write, so hand edits are judged too.
Anything it cannot read raises Unreadable: an unread control must never count as a match.
"""

import fnmatch
import re

import yaml

from .convert import DEFAULT_APPROVAL_TIMEOUT, approval_of, environment_name, limited

NO_CHECKS = {"approval": None, "alertGate": False, "exclusiveLock": False}
BRANCH_EQ = re.compile(r"eq\(variables\['Build\.SourceBranch'\],\s*'refs/heads/([\w./-]+)'\)")

SITUATIONS = [
    ("main", "A merge to main, and nobody has approved anything", {}),
    ("feature", "A build from feature/refunds", {"branch": "feature/refunds"}),
    ("qa-fails", "The QA deployment fails", {"fails": "QA", "approver": "colleague"}),
    ("self-approval", "The person who started the release approves it", {"approver": "requester"}),
    ("alert", "It is approved while a production alert is firing", {"approver": "colleague", "alert": True}),
    ("late-approval", "Approval arrives four days late", {"approver": "colleague", "waited": 4 * 24 * 60}),
    ("queue", "Three releases arrive while a deployment is running", None),
    ("secrets", "Which variable groups each stage can read", None),
    ("tasks", "Which tasks each stage runs", None),
]

QUEUE_AT_ONCE = "all three deploy at the same time"
QUEUE_ALL = "all deploy, one after another"
QUEUE_NEWEST = "only the newest waits, the one between is cancelled"


class Unreadable(ValueError):
    pass


def _need(ok, message):
    if not ok:
        raise Unreadable(message)


def _strings(value, what):
    values = value if isinstance(value, list) else [value]
    _need(all(isinstance(v, str) for v in values), f"{what} must be a name or a list of names.")
    return values


def _groups(variables):
    if variables is None:
        return []
    _need(isinstance(variables, (list, dict)), "variables must be a list or a mapping.")
    if isinstance(variables, dict):
        return []
    _need(all(isinstance(v, dict) and "template" not in v for v in variables), "Variable templates cannot be read.")
    return [str(v["group"]) for v in variables if "group" in v]


def _condition(text):
    """Returns (branch it requires or None, whether it still needs the earlier stage to succeed)."""
    if text is None or text == "succeeded()":
        return None, True
    if text == "always()":
        return None, False
    _need(isinstance(text, str), "A condition must be text.")
    text = text.strip()
    both = re.fullmatch(r"and\(\s*succeeded\(\),\s*(.+)\)", text)
    match = BRANCH_EQ.fullmatch(both.group(1) if both else text)
    _need(match, f"The rehearsal cannot read this condition: {text[:80]}")
    return match.group(1), bool(both)


def _steps(job):
    if "deployment" in job:
        try:
            steps = job["strategy"]["runOnce"]["deploy"]["steps"]
        except (KeyError, TypeError):
            raise Unreadable("A deployment job needs strategy, runOnce, deploy, steps.") from None
    else:
        steps = job.get("steps")
    _need(isinstance(steps, list) and all(isinstance(s, dict) and "task" in s for s in steps),
          "Every step must be a task. Templates and script shortcuts cannot be read.")
    return [(str(s["task"]), sorted((str(k), str(v)) for k, v in (s.get("inputs") or {}).items())) for s in steps]


def read_yaml(text, checks):
    try:
        doc = yaml.safe_load(text)
    except (yaml.YAMLError, RecursionError) as error:
        line = getattr(getattr(error, "problem_mark", None), "line", None)
        raise Unreadable("This is not valid YAML" + (f" near line {line + 1}." if line is not None else ".")) from None
    _need(isinstance(doc, dict) and isinstance(doc.get("stages"), list) and doc["stages"],
          "The YAML needs a list of stages.")
    trigger = doc.get("trigger", {"branches": {"include": ["*"]}})
    if isinstance(trigger, dict):
        trigger = (trigger.get("branches") or {}).get("include", [])
    triggers = [] if trigger == "none" else _strings(trigger, "trigger")
    shared = _groups(doc.get("variables"))
    stages, previous = [], None
    for raw in doc["stages"]:
        _need(isinstance(raw, dict) and isinstance(raw.get("stage"), str), "Every entry under stages needs a name.")
        name = raw["stage"]
        jobs = raw.get("jobs")
        _need(isinstance(jobs, list) and len(jobs) == 1 and isinstance(jobs[0], dict) and "template" not in jobs[0],
              f"Stage {name}: the rehearsal reads exactly one job per stage.")
        after = _strings(raw["dependsOn"], "dependsOn") if "dependsOn" in raw else [previous] if previous else []
        _need(all(a in [s["name"] for s in stages] for a in after), f"Stage {name} depends on a stage not above it.")
        environment = jobs[0].get("environment") if "deployment" in jobs[0] else None
        if isinstance(environment, dict):
            environment = environment.get("name")
        environment = str(environment).split(".")[0] if environment else None
        settings = {**NO_CHECKS, **checks.get(environment, {})}
        lock = None
        if settings["exclusiveLock"]:
            lock = raw.get("lockBehavior", doc.get("lockBehavior", "runLatest"))
            _need(lock in ("sequential", "runLatest"), "lockBehavior is sequential or runLatest.")
        branch, needs_success = _condition(raw.get("condition"))
        approval = settings["approval"]
        stages.append({
            "name": name, "after": after, "branch": branch, "needs_success": needs_success,
            "approval": approval, "alert_gate": settings["alertGate"],
            "queue": {None: QUEUE_AT_ONCE, "sequential": QUEUE_ALL, "runLatest": QUEUE_NEWEST}[lock],
            "groups": sorted(set(shared + _groups(raw.get("variables")))),
            "steps": _steps(jobs[0]), "environment": environment,
        })
        previous = name
    return {"triggers": triggers, "stages": stages}


def read_classic(release):
    stages = []
    for env in release["environments"]:
        after = [c["name"] for c in env["conditions"] if c["conditionType"] == "environmentState"]
        branches = [c["value"]["sourceBranch"] for c in env["conditions"] if c["conditionType"] == "artifact"]
        queue = QUEUE_AT_ONCE
        if limited(env):
            queue = QUEUE_NEWEST if env["executionPolicy"]["queueDepthCount"] == 1 else QUEUE_ALL
        stages.append({
            "name": env["name"], "after": after, "branch": branches[0] if branches else None, "needs_success": True,
            "approval": approval_of(env), "alert_gate": bool(env["preDeploymentGates"]["gates"]), "queue": queue,
            "groups": sorted(set(release["variableGroups"] + env["variableGroups"])),
            "steps": [(f"{t['task']}@{t['version']}", sorted(t["inputs"].items())) for t in env["workflowTasks"]],
            "environment": environment_name(env["name"]),
        })
    triggers = [c["sourceBranch"] for c in release["triggers"][0]["triggerConditions"]]
    return {"triggers": triggers, "stages": stages}


def _play(pipeline, branch="main", fails=None, approver=None, alert=False, waited=0):
    if not any(fnmatch.fnmatch(branch, t) for t in pipeline["triggers"]):
        return {s["name"]: "no release starts" for s in pipeline["stages"]}
    result = {}
    for s in pipeline["stages"]:
        approval = s["approval"]
        if s["needs_success"] and any(result[a] != "deploys" for a in s["after"]):
            state = "not started"
        elif s["branch"] and branch != s["branch"]:
            state = "skipped"
        elif approval and waited > approval.get("timeoutMinutes", DEFAULT_APPROVAL_TIMEOUT):
            state = "approval has expired"
        elif approval and (approver is None or (approver == "requester" and not approval.get("allowSelfApproval"))):
            state = "waits for approval"
        elif s["alert_gate"] and alert:
            state = "held by the alert"
        else:
            state = "fails" if fails == s["name"] else "deploys"
        result[s["name"]] = state
    return result


def _observe(pipeline, key, event):
    if event is not None:
        return _play(pipeline, **event)
    if key == "queue":
        return {s["name"]: s["queue"] for s in pipeline["stages"]}
    if key == "secrets":
        return {s["name"]: ", ".join(s["groups"]) or "none" for s in pipeline["stages"]}
    return {s["name"]: ", ".join(task for task, _ in s["steps"]) for s in pipeline["stages"]}


def rehearse(release, text, checks):
    """One row per situation. text=None shows the classic side alone."""
    classic = read_classic(release)
    new = None if text is None else read_yaml(text, checks)
    rows = []
    for key, title, event in SITUATIONS:
        old = _observe(classic, key, event)
        row = {"id": key, "title": title, "classic": old, "new": None, "same": False}
        if new:
            row["new"] = seen = _observe(new, key, event)
            row["same"] = old == seen
            # Same task names with different inputs is still a different deployment.
            if key == "tasks" and [s["steps"] for s in classic["stages"]] != [s["steps"] for s in new["stages"]]:
                row["same"] = False
        rows.append(row)
    return rows
