"""Plays the same situations through the classic release and through the YAML as written, and compares.

The YAML side reads the text itself, not what the converter meant to write, so hand edits are judged too.
Anything it cannot read raises Unreadable: an unread control must never count as a match.
"""

import fnmatch
import re

import yaml

from .convert import DEFAULT_APPROVAL_TIMEOUT, approval_of, environment_name, limited, yaml_inputs

NO_CHECKS = {"approval": None, "alertGate": False, "exclusiveLock": False}
BRANCH_EQ = re.compile(r"eq\(variables\['Build\.SourceBranch'\],\s*'refs/heads/([\w./-]+)'\)")

SITUATIONS = [
    ("main", "A build from main, and nobody has approved it", {}),
    ("feature", "A build from feature/refunds", {"branch": "feature/refunds"}),
    ("dev-fails", "The Dev deployment fails", {"fails": "Dev", "approver": "colleague"}),
    ("qa-fails", "The QA deployment fails", {"fails": "QA", "approver": "colleague"}),
    ("self-approval", "The person who started the release approves it", {"approver": "requester"}),
    ("alert", "It is approved while a production alert is firing", {"approver": "colleague", "alert": True}),
    ("late-approval", "Approval arrives after four days", {"approver": "colleague", "waited": 4 * 24 * 60}),
    ("queue", "Three releases arrive while a deployment is running", None),
    ("starts", "What starts a release", None),
    ("secrets", "Which variable groups each stage can read", None),
    ("tasks", "Which tasks each stage runs", None),
]

QUEUE_AT_ONCE = "all three deploy at the same time"
QUEUE_ALL = "all deploy, one after another"
QUEUE_NEWEST = "only the newest deploys, the other two are cancelled"


class Unreadable(ValueError):
    pass


def _need(ok, message):
    if not ok:
        raise Unreadable(message)


class _Loader(yaml.BaseLoader):
    """Every value stays text. Repeated keys and aliases are refused: a reader could take them two ways."""

    def compose_node(self, parent, index):
        _need(not self.check_event(yaml.AliasEvent), "The rehearsal does not read YAML aliases (*name).")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        keys = [k.value for k, _ in node.value if isinstance(k, yaml.ScalarNode)]
        for key in keys:
            _need(keys.count(key) == 1,
                  f"'{key[:60]}' is written twice in the block at line {node.start_mark.line + 1}.")
        return super().construct_mapping(node, deep)


def _only(value, where, known):
    """An unknown setting can switch a control off, so it stops the rehearsal instead of being skipped."""
    _need(isinstance(value, dict), f"{where} must be a block of settings.")
    for key in value:
        _need(key in known, f"{where}: the rehearsal does not read '{key[:60]}', so it cannot clear this file.")
    return value


def _strings(value, what):
    values = value if isinstance(value, list) else [value]
    _need(all(isinstance(v, str) and v and "," not in v for v in values), f"{what} must be a name or a list of names.")
    return values


def _groups(variables, where):
    _need(isinstance(variables, list), f"{where}: variables must be a list of variable groups.")
    return _strings([_only(v, f"{where}, variables", {"group"}).get("group") for v in variables], "A variable group")


def _condition(text):
    """Returns (branch it requires or None, whether it still needs the earlier stage to succeed)."""
    _need(isinstance(text, str), "A condition must be text.")
    text = text.strip()
    if text == "succeeded()":
        return None, True
    if text == "always()":
        return None, False
    both = re.fullmatch(r"and\(\s*succeeded\(\),\s*(.+)\)", text)
    match = BRANCH_EQ.fullmatch(both.group(1) if both else text)
    _need(match, f"The rehearsal cannot read this condition: {text[:80]}")
    return match.group(1), bool(both)


def _branches(trigger, where):
    """Branch names from none, a plain list, or branches/include."""
    if trigger == "none":
        return []
    if isinstance(trigger, dict):
        trigger = _only(trigger, where, {"branches"}).get("branches")
        if isinstance(trigger, dict):
            trigger = _only(trigger, f"{where}, branches", {"include"}).get("include")
    _need(isinstance(trigger, list), f"{where} must be none or a list of branches.")
    return _strings(trigger, where)


def _build(doc):
    """Returns (the build it deploys, the branches whose finished builds start it)."""
    if "resources" not in doc:
        return "none", []
    pipelines = _only(doc["resources"], "resources", {"pipelines"}).get("pipelines")
    _need(isinstance(pipelines, list) and len(pipelines) == 1, "resources must list exactly one pipeline.")
    build = _only(pipelines[0], "resources, pipelines", {"pipeline", "source", "trigger"})
    _need("trigger" in build, "The pipeline under resources needs a trigger: none, or a list of branches.")
    return _build_label(build.get("source"), build.get("pipeline")), _branches(build["trigger"], "resources, trigger")


def _build_label(source, alias):
    return f"{source}, unpacked as {alias}"


def _steps(job, where):
    strategy = _only(job.get("strategy"), f"{where}, strategy", {"runOnce"})
    once = _only(strategy.get("runOnce"), f"{where}, runOnce", {"deploy"})
    steps = _only(once.get("deploy"), f"{where}, deploy", {"steps"}).get("steps")
    _need(isinstance(steps, list), f"{where}: deploy needs a list of steps.")
    read = []
    for step in steps:
        _only(step, f"{where}, steps", {"task", "displayName", "inputs"})
        _need(re.fullmatch(r"[\w.-]+@\d+", step.get("task", "")), f"{where}: every step must be a task such as Name@1.")
        inputs = step.get("inputs", {})
        _need(isinstance(inputs, dict) and all(isinstance(v, str) for v in inputs.values()),
              f"{where}: the inputs of {step['task'][:60]} must be names with text values.")
        read.append((step["task"], inputs))
    return read


def read_yaml(text, checks):
    try:
        doc = yaml.load(text, Loader=_Loader)
    except (yaml.YAMLError, RecursionError) as error:
        line = getattr(getattr(error, "problem_mark", None), "line", None)
        raise Unreadable("This is not valid YAML" + (f" near line {line + 1}." if line is not None else ".")) from None
    _need(isinstance(doc, dict) and isinstance(doc.get("stages"), list) and doc["stages"],
          "The YAML needs a list of stages.")
    _only(doc, "Top of the file", {"name", "trigger", "resources", "variables", "lockBehavior", "stages"})
    # Azure Pipelines runs on a push to any branch when the file has no trigger.
    pushes = _branches(doc["trigger"], "trigger") if "trigger" in doc else ["*"]
    build, builds = _build(doc)
    shared = _groups(doc.get("variables", []), "Top of the file")
    stages, previous = [], None
    for raw in doc["stages"]:
        _need(isinstance(raw, dict) and isinstance(raw.get("stage"), str), "Every entry under stages needs a name.")
        name = raw["stage"]
        where = f"Stage {name[:60]}"
        _need(name not in [s["name"] for s in stages], f"{where} is there twice.")
        _only(raw, where, {"stage", "displayName", "dependsOn", "condition", "lockBehavior", "variables", "jobs"})
        jobs = raw.get("jobs")
        _need(isinstance(jobs, list) and len(jobs) == 1 and isinstance(jobs[0], dict) and "deployment" in jobs[0],
              f"{where}: the rehearsal reads exactly one deployment job per stage.")
        job = _only(jobs[0], f"{where}, job", {"deployment", "displayName", "environment", "strategy"})
        after = _strings(raw["dependsOn"], "dependsOn") if "dependsOn" in raw else [previous] if previous else []
        _need(all(a in [s["name"] for s in stages] for a in after), f"{where} depends on a stage that is not above it.")
        environment = job.get("environment")
        if isinstance(environment, dict):
            environment = _only(environment, f"{where}, environment", {"name"}).get("name")
        _need(isinstance(environment, str) and environment, f"{where}: the deployment job needs an environment.")
        environment = environment.split(".")[0]
        settings = {**NO_CHECKS, **checks.get(environment, {})}
        lock = None
        if settings["exclusiveLock"]:
            lock = raw.get("lockBehavior", doc.get("lockBehavior", "runLatest"))
            _need(lock in ("sequential", "runLatest"), "lockBehavior is sequential or runLatest.")
        branch, needs_success = _condition(raw.get("condition", "succeeded()"))
        stages.append({
            "name": name, "after": after, "branch": branch, "needs_success": needs_success,
            "approval": settings["approval"], "alert_gate": settings["alertGate"],
            "queue": {None: QUEUE_AT_ONCE, "sequential": QUEUE_ALL, "runLatest": QUEUE_NEWEST}[lock],
            "groups": sorted(set(shared + _groups(raw.get("variables", []), where))),
            "steps": _steps(job, where), "environment": environment,
        })
        previous = name
    return {"build": build, "builds": builds, "pushes": pushes, "stages": stages}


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
            "steps": [(f"{t['task']}@{t['version']}", yaml_inputs(t)) for t in env["workflowTasks"]],
            "environment": environment_name(env["name"]),
        })
    build = release["artifacts"][0]
    builds = [c["sourceBranch"] for c in release["triggers"][0]["triggerConditions"]]
    return {"build": _build_label(build["definition"], build["alias"]), "builds": builds, "pushes": [],
            "stages": stages}


def _play(pipeline, branch="main", fails=None, approver=None, alert=False, waited=0):
    if not any(fnmatch.fnmatch(branch, t) for t in pipeline["builds"] + pipeline["pushes"]):
        return {s["name"]: "no release starts" for s in pipeline["stages"]}
    result = {}
    for s in pipeline["stages"]:
        approval = s["approval"]
        approvers = " or ".join(approval["approvers"]) or "nobody" if approval else ""
        minutes = approval.get("timeoutMinutes", DEFAULT_APPROVAL_TIMEOUT) if approval else 0
        earlier = [result[a] for a in s["after"]]
        still_open = any(r.startswith(("waits", "held")) for r in earlier)
        if still_open or (s["needs_success"] and any(r != "deploys" for r in earlier)):
            state = "not started"
        elif s["branch"] and branch != s["branch"]:
            state = "skipped"
        elif approval and waited > minutes:
            state = f"approval expired after {minutes / 1440:g} days"
        elif approval and (approver is None or (approver == "requester" and not approval.get("allowSelfApproval"))):
            state = f"waits for approval by {approvers}"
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
    if key == "starts":
        return {"Build": pipeline["build"],
                "When it finishes on": ", ".join(sorted(pipeline["builds"])) or "no branch",
                "Or a push to": ", ".join(sorted(pipeline["pushes"])).replace("*", "any branch") or "no branch"}
    return {s["name"]: ", ".join(task for task, _ in s["steps"]) for s in pipeline["stages"]}


def _name_changed_inputs(row, classic, new):
    """Same task names with different inputs is still a different deployment, so say which input."""
    for old, stage in zip(classic["stages"], new["stages"], strict=False):
        if old["name"] == stage["name"] and row["new"][old["name"]] == row["classic"][old["name"]]:
            changed = {k for (_, a), (_, b) in zip(old["steps"], stage["steps"], strict=True)
                       for k in a.keys() | b.keys() if a.get(k) != b.get(k)}
            if changed:
                row["new"][stage["name"]] += f" (changed: {', '.join(sorted(changed))})"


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
            if key == "tasks":
                _name_changed_inputs(row, classic, new)
            row["same"] = old == seen
        rows.append(row)
    return rows
