"""Decides whether a release may go out while agent runs are open, and what each way out would cost."""

import copy
import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .plan import BadInput, World, read_plan
from .runs import Run, moment, read_runs, stamp
from .walk import UNKNOWN, Budget, Failure, Walker, check_contracts, parse_definition

SHORT_WAIT = timedelta(hours=12)
# Least to own afterwards comes first. Waiting ranks by its length, see _rank.
EFFORT = {"allow": 0, "keep": 0, "beside": 2, "accept": 3, "leave": 4, "restart": 5, "wait": 6}


@dataclass
class Release:
    before: World
    after: World
    contracts: dict
    runs: list[Run]
    window: datetime
    budget: Budget
    rename: dict[str, str] = field(default_factory=dict)
    stopped: set[str] = field(default_factory=set)
    broken: dict[str, list[Failure]] = field(default_factory=dict)  # run -> what fails without this release

    def copy(self):
        return Release(
            self.before,
            copy.deepcopy(self.after),
            {**self.contracts, "code": dict(self.contracts["code"])},
            self.runs,
            self.window,
            self.budget,
            dict(self.rename),
            set(self.stopped),
            self.broken,
        )


@dataclass
class Finding:
    id: str
    failure: Failure
    runs: list[Run] = field(default_factory=list)
    machines: list[str] = field(default_factory=list)  # whose new runs fail too


@dataclass
class Picture:
    rows: list[dict]
    findings: dict[str, Finding]
    unjudged: list[str]
    count: dict[str, int]


# --- one look at the release


def look(release):
    """Every open run and one new run per workflow, against AWS as it would be after the apply."""
    findings, unjudged, rows = {}, [], []

    def add(failure, run=None, machine=None):
        found = findings.setdefault(failure.key, Finding(failure.key, failure))
        if run and run not in found.runs:
            found.runs.append(run)
        if machine and machine not in found.machines:
            found.machines.append(machine)

    for run in release.runs:
        row, failures, notes = _open_run(release, run)
        rows.append(row)
        unjudged += [f"{run.name}: {n}" for n in notes]
        for failure in failures:
            add(failure, run=run)
    for name, walk in new_runs(release).items():
        if isinstance(walk, str):
            unjudged.append(f"New runs of {name}: {walk}")
            continue
        unjudged += [f"New runs of {name}: {n}" for n in walk.unjudged]
        for failure in walk.failures:
            add(failure, machine=name)
    count = dict.fromkeys(("fails", "safe", "ends", "unknown", "already", "restarted"), 0)
    for row in rows:
        count[row["status"]] += 1
    return Picture(rows, findings, unjudged, count)


def _open_run(release, run):
    row = {
        "id": run.arn,
        "name": run.name,
        "machine": run.machine,
        "state": run.state,
        "started": stamp(run.started),
        "ends": stamp(run.ends),
        "older": run.older,
        "status": "safe",
        "certain": True,
        "why": "",
        "failures": [],
        "calls": [],
    }

    def done(status, why="", failures=(), notes=()):
        return row | {"status": status, "why": why, "failures": [show(f) for f in failures]}, failures, notes

    if run.arn in release.stopped:
        return done("restarted", "stopped before the apply and started again after it")
    if run.ends and run.ends <= release.window:
        return done("ends", "its time limit ends it before the release window")
    machine = release.after.machines.get(run.machine)
    if machine is None or machine.replaced:
        said = f"the plan replaces or deletes {run.machine}, and AWS stops the runs of a deleted state machine"
        failure = Failure("stopped", run.machine, run.state, said, (run.state,))
        return done("fails", said, [failure])
    if run.problem:
        return done("unknown", run.problem, notes=[run.problem])

    def follow(world):
        walker = Walker(run.definition, world, release.before, release.contracts, release.budget)
        return walker.run(run.state, run.data, called=True)

    if run.arn not in release.broken:
        release.broken[run.arn] = follow(release.before).failures
    then = follow(release.after)
    row["calls"] = _once(then.calls)
    old = {(f.kind, f.target, f.state) for f in release.broken[run.arn]}
    failures = _once_each([f for f in then.failures if (f.kind, f.target, f.state) not in old])
    if failures:
        row["certain"] = not then.clean_end
        return done("fails", failures[0].message, failures, then.unjudged)
    if then.failures:
        return done("already", f"already broken before this release: {then.failures[0].message}")
    if then.unjudged:
        return done("unknown", then.unjudged[0], notes=then.unjudged)
    return done("safe", "every step it can still take works after the apply")


def new_runs(release, world=None, before=False):
    """One run from the start of each workflow, on the new definition or, for a rollback, on the old one."""
    result = {}
    world = world or release.after
    for name, machine in (release.before if before else release.after).machines.items():
        definition = parse_definition(machine.definition, name, machine.role)
        start = release.contracts.get("starts", {}).get(name)
        if isinstance(definition, str):
            result[name] = definition
        elif start is None:
            result[name] = "no example start input in the contracts file"
        else:
            definition.rename = {} if before else release.rename
            walker = Walker(definition, world, release.before, release.contracts, release.budget, strict=True)
            walk = walker.run(definition.start, copy.deepcopy(start), known=False)
            walk.failures = _once_each(walk.failures)
            result[name] = walk
    return result


def _once(calls):
    found = {}
    for call in calls:
        found.setdefault((call["state"], call["function"]), call)
    return list(found.values())


def _once_each(failures):
    found = {}
    for failure in failures:
        found.setdefault((failure.key, failure.state), failure)
    return list(found.values())


def plain(value):
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return "(not known yet)" if value is UNKNOWN else value


def show(failure):
    return {
        "finding": failure.key,
        "kind": failure.kind,
        "state": failure.state,
        "message": failure.message,
        "route": list(failure.route),
        "caughtBy": failure.caught_by,
        "sent": plain(failure.sent),
        "needs": plain(failure.needs),
    }


# --- ways out


def bare_names(release):
    """Functions that some workflow calls without an alias or version."""
    texts = [str(m.definition) for m in release.before.machines.values()]
    texts += [repr(r.definition.states) for r in release.runs if not isinstance(r.definition, str)]
    return {m for text in texts for m in re.findall(r""":function:([\w-]+)\\?["']""", text)} | {
        m for text in texts for m in re.findall(r"""FunctionName["']: ["']([\w-]+)["']""", text)
    }


def options_for(finding, release):
    kind, target = finding.failure.kind, finding.failure.target
    both = target in release.before.functions and target in release.after.functions
    found = []
    if kind == "payload" and both and release.before.functions[target].latest in release.contracts["code"]:
        found.append("accept")
    if kind in ("payload", "shape") and both and target not in release.rename:
        found += ["beside", "leave"]
    if kind in ("gone", "stopped"):
        name = target.split(":")[0]
        world = release.before
        if name in world.functions or name in world.machines or _place(world, name)[0]:
            found.append("keep")
    if kind == "denied":
        found.append("allow")
        role = target.split(":")[0]
        if role in release.before.roles:
            found.append("leave")
    if finding.runs:
        if all(r.ends for r in finding.runs):
            found.append("wait")
        found.append("restart")
    return found


def _place(world, label):
    for part in ("queues", "tables"):
        for key in getattr(world, part):
            if key.rsplit("/", 1)[-1] == label:
                return part, key
    return "", ""


def apply_fix(release, finding, option):
    """The release as it would be with this way out taken."""
    new = release.copy()
    kind, target = finding.failure.kind, finding.failure.target
    before, after = new.before, new.after
    if option == "restart":
        new.stopped |= {r.arn for r in finding.runs}
    elif option == "allow":
        role = after.roles.get(target.split(":")[0])
        rule = {"Effect": "Allow", "Action": finding.failure.needs, "Resource": finding.failure.sent}
        if role is None:
            role = after.roles[target.split(":")[0]] = copy.deepcopy(before.roles[target.split(":")[0]])
        role.statements.append(rule)
    elif option == "leave" and kind == "denied":
        name = target.split(":")[0]
        after.roles[name] = copy.deepcopy(before.roles[name])
    elif option == "keep" and kind == "stopped":
        after.machines[target] = copy.deepcopy(before.machines[target])
    elif option in ("keep", "leave"):
        name = target.split(":")[0]
        part, key = _place(before, name)
        if name in before.functions:
            after.functions[name] = copy.deepcopy(before.functions[name])
        elif part:
            getattr(after, part)[key] = getattr(before, part)[key]
    elif option == "accept":
        old = new.contracts["code"][before.functions[target].latest]
        code = after.functions[target].latest
        entry = new.contracts["code"][code]
        both = {"anyOf": [entry.get("accepts", True), old.get("accepts", True)]}
        new.contracts["code"][code] = entry | {"accepts": both}
    elif option == "beside":
        updated, old = after.functions[target], before.functions[target]
        if target in bare_names(release):
            second = copy.deepcopy(updated)
            second.arn = re.sub(r":function:.*", f":function:{target}-next", updated.arn)
            after.functions[f"{target}-next"] = second
            after.functions[target] = copy.deepcopy(old)
            new.rename[target] = f"{target}-next"
        else:
            updated.aliases = updated.aliases | old.aliases | {"next": updated.newest}
            new.rename[target] = ":next"
    return new


def last_end(finding):
    ends = [r.ends for r in finding.runs]
    return max(ends) if ends and all(ends) else None


def try_option(release, finding, option, known):
    if option == "wait":
        tried = release.copy()
        tried.window = last_end(finding)
    else:
        tried = apply_fix(release, finding, option)
    picture = look(tried)
    causes = [i for i in picture.findings if i not in known]
    left = picture.findings.get(finding.id)
    blocked = [i for i in causes if picture.findings[i].failure.kind != "denied"]
    return {
        "option": option,
        "label": label(release, finding, option),
        "cost": cost(release, finding, option),
        "works": left is None and not blocked,
        "still": _still(finding, left, [picture.findings[i] for i in blocked]),
        "causes": causes,
        "window": stamp(tried.window) if option == "wait" else None,
    }


def _still(finding, left, blocked):
    parts = []
    if left and left.runs:
        parts.append(f"{count_runs(len(left.runs))} would still fail")
    if left and left.machines and finding.machines:
        parts.append(f"new runs of {', '.join(left.machines)} would still fail")
    elif left and left.machines:
        blocked = [left, *blocked]
    for item in blocked:
        who = f"new runs of {', '.join(item.machines)}" if item.machines else count_runs(len(item.runs))
        parts.append(f"{who} would then fail at {item.failure.state}: {item.failure.message}")
    return ". ".join(p[0].upper() + p[1:] for p in parts)


def count_runs(number):
    return f"{number} open run{'' if number == 1 else 's'}"


def day(when):
    return when.strftime("%a %d %b %H:%M UTC")


def length(span):
    hours = max(1, round(span.total_seconds() / 3600))
    if hours < 48:
        return f"{hours} h"
    return f"{hours // 24} days" + (f" {hours % 24} h" if hours % 24 else "")


def label(release, finding, option):
    target = finding.failure.target
    name = target.split(":")[0]
    if option == "allow":
        return f"Allow {target.split(':', 1)[1]} in the role {name}"
    if option == "keep":
        return f"Keep {name} for now"
    if option == "leave":
        return f"Leave the change to role {name} out" if finding.failure.kind == "denied" else f"Leave {name} out of it"
    if option == "accept":
        return f"Make the new {name} accept old input too"
    if option == "beside":
        how = "a second function" if target in bare_names(release) else "a second alias"
        return f"Run old and new {name} side by side, with {how}"
    if option == "wait":
        return f"Move the window to {day(last_end(finding))}"
    return f"Stop {count_runs(len(finding.runs))} and start again"


def cost(release, finding, option):
    target, until = finding.failure.target.split(":")[0], last_end(finding)
    clean = f"Remove it after {day(until)}." if until else "Remove it when no old run is left."
    if not finding.runs:
        clean = "It stays."
    if option == "allow":
        return f"One line in the policy. {clean}"
    if option == "keep":
        return f"The clean-up of {target} moves to a later release. {clean}"
    if option == "leave":
        return f"The change to {target} misses this release."
    if option == "accept":
        return f"A code change by the {target} team, a new image and a new staging run."
    if option == "beside":
        if target in bare_names(release):
            return "A second function to own. Old runs call the bare name, which always runs the newest code. " + clean
        return f"Old runs keep the alias they use, new runs get their own. {clean}"
    if option == "wait":
        names = ", ".join(sorted({r.machine for r in finding.runs}))
        return f"{length(until - release.window)} later, and no new {names} runs may start until then."
    return "Work done so far is lost, people are asked again, and each job needs the start input of the new workflow."


def _rank(release, finding, option):
    if option == "wait":
        return 1 if last_end(finding) - release.window <= SHORT_WAIT else EFFORT["wait"]
    return EFFORT[option]


# --- the report


def check(plan, contracts, runs, window, fixes, seconds=8.0, budget=None):
    budget = budget or Budget(seconds)
    before, after = read_plan(plan)
    check_contracts(contracts)
    contracts = {"callbacks": {}, "starts": {}} | contracts
    exported, open_runs = read_runs(runs, before)
    at = moment(window, "window") if window else exported
    if at < exported:
        raise BadInput(f"The window is before the open runs were exported ({day(exported)}). Choose a later time.")
    release = Release(before, after, contracts, open_runs, at, budget)

    first = picture = look(release)
    listed, chosen, dropped = {}, [], []
    for item in picture.findings.values():
        listed[item.id] = {"finding": item, "causedBy": None, "at": release, "known": set(picture.findings)}
    for wanted, option in fixes:
        finding = picture.findings.get(wanted)
        if finding is None or option not in options_for(finding, release) or option == "wait":
            dropped.append(wanted)
            continue
        listed[wanted]["at"], listed[wanted]["known"] = release, set(picture.findings)
        chosen.append((finding, option, release))
        release = apply_fix(release, finding, option)
        picture = look(release)
        for item in picture.findings.values():
            if item.id not in listed:
                listed[item.id] = {"finding": item, "causedBy": wanted, "at": release, "known": set()}
    picked = {f.id: o for f, o, _ in chosen}

    findings = []
    for name, entry in listed.items():
        still_open = name in picture.findings
        if not still_open and name not in picked:
            continue
        finding, base, known = entry["finding"], entry["at"], entry["known"]
        if name not in picked:
            finding, base, known = picture.findings[name], release, set(picture.findings)
        options = [try_option(base, finding, o, known) for o in options_for(finding, base)]
        working = sorted((o for o in options if o["works"]), key=lambda o: _rank(base, finding, o["option"]))
        findings.append(
            {
                "id": name,
                "kind": finding.failure.kind,
                "target": finding.failure.target,
                "state": finding.failure.state,
                "message": finding.failure.message,
                "runs": [r.name for r in finding.runs],
                "newRuns": finding.machines,
                "open": still_open,
                "chosen": picked.get(name),
                "causedBy": entry["causedBy"],
                "options": options,
                "advice": working[0]["option"] if working else None,
            }
        )
    verdict = "hold" if picture.findings else "by_hand" if picture.unjudged else "go"
    rollback = roll_back(release) if verdict != "hold" else None
    report = {
        "verdict": verdict,
        "exportedAt": stamp(exported),
        "window": stamp(at),
        "open": len(open_runs),
        "count": picture.count,
        "failedAtFirst": first.count["fails"],
        "runs": picture.rows,
        "findings": findings,
        "unjudged": picture.unjudged,
        "rollback": rollback,
        "edits": [edit(base, f, o) for f, o, base in chosen if o != "restart"],
        "fixes": [{"finding": f.id, "option": o} for f, o, _ in chosen],
        "dropped": dropped,
    }
    report["headline"], report["because"] = headline(report)
    report["runbook"] = runbook(report, chosen, release) if verdict != "hold" else []
    report["note"] = note(report, chosen)
    return report


def take_advice(plan, contracts, runs, window, fixes):
    """Takes the advised way out for every open point, and for the points those bring up, until none is left."""
    fixes, budget = list(fixes), Budget(8.0)
    for _ in range(8):
        report = check(plan, contracts, runs, window, fixes, budget=budget)
        todo = [f for f in report["findings"] if f["open"] and f["advice"]]
        if not todo:
            break
        fixes = [(f["finding"], f["option"]) for f in report["fixes"]]
        for finding in todo:
            if finding["advice"] == "wait":
                window = max(report["window"], *(o["window"] for o in finding["options"] if o["window"]))
            else:
                fixes.append((finding["id"], finding["advice"]))
    return report


def roll_back(release):
    """Two ways to go back once new runs have started. Which one is safe depends on what those runs need."""
    fresh = new_runs(release)
    old_world = copy.deepcopy(release.before)
    for name, function in release.after.functions.items():
        if name in old_world.functions and not function.fresh:
            old_world.functions[name].versions |= function.versions

    problems, skipped = [], []
    for name, walk in fresh.items():
        if isinstance(walk, str):
            skipped.append(f"{name}: {walk}")
            continue
        machine = release.after.machines[name]
        definition = parse_definition(machine.definition, name, machine.role)
        definition.rename = release.rename
        for state, data in walk.waits.items():
            walker = Walker(definition, old_world, release.after, release.contracts, release.budget)
            found = walker.run(state, data, called=True, known=False)
            skipped += [f"{name}: {n}" for n in found.unjudged]
            for failure in found.failures:
                said = f"{name} runs parked at {state} would fail at {failure.state}: "
                said += failure.message.replace("after the apply", "after the revert").replace("the new ", "the old ")
                if said not in problems:
                    problems.append(said)
    back = []
    for name, walk in new_runs(release, before=True).items():
        if isinstance(walk, str):
            skipped.append(f"{name}: {walk}")
        else:
            skipped += [f"{name}: {n}" for n in walk.unjudged]
            back += [f"{name} runs started on the old workflow would fail: {f.message}" for f in walk.failures]
    return {
        "everything": {"clean": not problems and not skipped, "problems": problems},
        "workflow": {"clean": not back and not skipped, "problems": back},
        "unjudged": sorted(set(skipped)),
    }


def headline(report):
    count, total = report["count"], report["open"]
    if report["verdict"] == "hold":
        new = sorted({m for f in report["findings"] if f["open"] for m in f["newRuns"]})
        if count["fails"]:
            text = f"Hold. {count['fails']} of {count_runs(total)} would fail after this apply."
            older = "They started before the release, and break at a later step, not at the apply."
            if any(f["kind"] == "stopped" and f["open"] for f in report["findings"]):
                older = "They started before the release. The apply itself stops some of them."
            return text, older + (f" New runs of {', '.join(new)} would fail too." if new else "")
        return f"Hold. New runs of {', '.join(new)} would fail after this apply.", "The open runs are safe."
    if report["verdict"] == "by_hand":
        return "Check by hand. Nothing found fails, but not everything could be read.", report["unjudged"][0]
    kept = count["safe"]
    text = (
        f"Go. {count_runs(kept)} survive{'s' if kept == 1 else ''} this apply, and new runs work."
        if kept
        else "Go. New runs work after this apply."
    )
    lost = f"{count_runs(count['restarted'])} must be stopped first and started again. " if count["restarted"] else ""
    if count["ends"]:
        lost += (
            f"{count['ends']} more reach{'es its' if count['ends'] == 1 else ' their'} time limit before the window. "
        )
    if count["already"]:
        lost += f"{count_runs(count['already'])} would fail with or without this release. "
    back = report["rollback"]
    if back["everything"]["clean"]:
        return text, lost + "If it goes wrong, the whole release can be reverted."
    if back["workflow"]["clean"]:
        return text, lost + "If it goes wrong, put back the workflow definitions only. A full revert breaks new runs."
    return text, lost + "There is no clean way back once new runs have started. Watch the first ones closely."


def edit(release, finding, option):
    """The Terraform or contract change behind a chosen way out."""
    failure = finding.failure
    name = failure.target.split(":")[0]
    slug = re.sub(r"\W", "_", name)
    text = ""
    if option == "allow":
        text = f'# in the policy of role {name}\n{{\n  Effect   = "Allow"\n  Action   = "{failure.needs}"\n'
        text += f'  Resource = "{failure.sent}"\n}}'
    elif option in ("keep", "leave"):
        what = f"the policy of role {name}" if failure.kind == "denied" else name
        text = f"# Put {what} back in the code as it is live now,\n# so that the plan shows no change for it."
    elif option == "accept":
        code = release.after.functions[name].latest
        text = f"# {code}: accept the input of {release.before.functions[name].latest} as well\n# {failure.message}"
    elif option == "beside" and name in bare_names(release):
        text = f'resource "aws_lambda_function" "{slug}_next" {{\n  function_name = "{name}-next"\n'
        text += f"  image_uri     = # {release.after.functions[name].latest}\n  # all else as in {name}\n}}\n"
        text += f"# {name} itself stays on {release.before.functions[name].latest}\n"
        text += f"# New workflow definitions call {name}-next"
    elif option == "beside":
        old = release.before.functions[name]
        for alias, version in old.aliases.items():
            text += f'# alias {alias} of {name}: pin it\nfunction_version = "{version}"\n\n'
        text += f'resource "aws_lambda_alias" "{slug}_next" {{\n  name             = "next"\n'
        text += f'  function_name    = "{name}"\n  function_version = # the version this apply publishes\n}}\n'
        text += f"# New workflow definitions call {name}:next"
    until = last_end(finding)
    return {"finding": finding.id, "title": label(release, finding, option), "code": text, "until": stamp(until)}


def runbook(report, chosen, release):
    steps = [f"Merge: {label(base, f, o)}." for f, o, base in chosen if o != "restart"]
    for finding, option, _ in chosen:
        if option == "restart":
            steps.append(
                f"Tell the people behind these runs, then stop them: {', '.join(r.name for r in finding.runs)}."
            )
    steps.append(
        ("Plan again with these changes. " if steps else "")
        + "Just before the apply, export the open runs again and check them here with the plan. "
        + "New runs may have started."
    )
    steps.append("Apply roles, functions and aliases first. Apply the state machines last.")
    steps.append("Start one run of each workflow, and answer one open run that waits for a person.")
    if any(o == "restart" for _, o, _ in chosen):
        steps.append("Start the stopped runs again.")
    back = report["rollback"]
    if back["everything"]["clean"]:
        steps.append("If it goes wrong: revert the commit and apply.")
    elif back["workflow"]["clean"]:
        steps.append(
            "If it goes wrong: put back the state machine definitions only. Leave roles, functions and aliases."
        )
    elif back["everything"]["problems"] and back["workflow"]["problems"]:
        steps.append("If it goes wrong: stop new starts and fix forward. No rollback is clean.")
    else:
        steps.append(
            "If it goes wrong: no rollback is confirmed as safe. Settle the points not judged before the apply."
        )
    ends = [r.ends for f, o, _ in chosen if o in ("allow", "keep", "beside", "accept") for r in f.runs]
    if ends and all(ends):
        steps.append(f"Clean up after {day(max(ends))}, when the last old run has reached its time limit.")
    elif ends:
        steps.append("Clean up when no old run is left. Some have no time limit, so set one.")
    return steps


def note(report, chosen):
    """The status message for people who do not read Terraform."""
    count = report["count"]
    lines = [f"Release status for {day(moment(report['window'], 'window'))}: {report['headline']}"]
    if report["verdict"] == "hold":
        todo = [f for f in report["findings"] if f["open"]]
        lines.append(report["because"])
        lines.append(f"{len(todo)} change{'' if len(todo) == 1 else 's'} still needed before it can go out:")
        for item in todo:
            best = next((o for o in item["options"] if o["option"] == item["advice"]), None)
            lines.append(f"- {best['label'] if best else item['message']}")
    else:
        if chosen:
            lines.append(f"{report['failedAtFirst']} runs would have failed. What we changed:")
            lines += [f"- {label(base, f, o)}" for f, o, base in chosen]
        lines.append(report["because"])
    if count["restarted"]:
        lines.append(f"{count['restarted']} jobs start again from the beginning. Their reviewers will be asked again.")
    return "\n".join(lines)
