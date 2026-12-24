"""Replay the stuck update, judge every red resource, and predict what `continue-update-rollback` will do."""
from dataclasses import dataclass, field

from . import events, reconcile, rules, runbook, template
from .errors import InputError
from .events import STACK, Case, Resource

FAILED_STATE, DONE_STATE = "UPDATE_ROLLBACK_FAILED", "UPDATE_ROLLBACK_COMPLETE"
RUNS_CODE = {
    "AWS::Lambda::Function", "AWS::ECS::Service", "AWS::AutoScaling::AutoScalingGroup", "AWS::EC2::Instance",
    "AWS::EKS::Nodegroup", "AWS::EKS::Cluster", "AWS::ElasticBeanstalk::Environment", "AWS::Batch::JobDefinition",
}
HOLDS_DATA = {
    "AWS::RDS::DBInstance", "AWS::RDS::DBCluster", "AWS::DynamoDB::Table", "AWS::S3::Bucket", "AWS::SQS::Queue",
    "AWS::EFS::FileSystem", "AWS::EC2::Volume", "AWS::ElastiCache::ReplicationGroup", "AWS::Kinesis::Stream",
    "AWS::Logs::LogGroup", "AWS::Cognito::UserPool", "AWS::OpenSearchService::Domain", "AWS::Redshift::Cluster",
}
ADVICE = {
    "ROLLBACK_COMPLETE": "The first create failed, so there is no earlier state to go back to. The only way on is to delete "
                         "the stack and create it again.",
    "ROLLBACK_FAILED": "The first create failed and so did its clean-up. Fix what blocks the deletion. Delete the stack. If it "
                       "ends in DELETE_FAILED, delete it again with --retain-resources for what is stuck.",
    "UPDATE_FAILED": "The update stopped with rollback turned off. Either fix the cause and update again, or go back with "
                     "`aws cloudformation rollback-stack`.",
    "DELETE_FAILED": "A deletion got stuck. Delete again with --retain-resources for the resources that refuse.",
    DONE_STATE: "The stack is healthy: the rollback finished. Correct the change and deploy again.",
    "UPDATE_COMPLETE": "The stack is healthy: the last update went through.",
    "CREATE_COMPLETE": "The stack is healthy: it was created without a failure.",
}


@dataclass
class State:
    status: str
    skipped: list[str] = field(default_factory=list)
    done: set[str] = field(default_factory=set)
    late: dict[str, str] = field(default_factory=dict)  # resources that failed in a dry run, with the reason


class Engine:
    def __init__(self, text: str, given: dict):
        self.case: Case = events.read(text)
        self.old: dict[str, dict] = {}
        self.new: dict[str, dict] = {}
        self.text: dict[str, dict] = {}
        for stack, pair in given.items():
            if stack not in self.case.stacks:
                continue
            for version, target in (("before", self.old), ("attempted", self.new)):
                body = (pair or {}).get(version) or ""
                if not body.strip():
                    continue
                try:
                    target[stack] = template.parse(body)
                except InputError as err:
                    label = "before the update" if version == "before" else "of the failed update"
                    raise InputError(f"Template of {stack} {label}: {err}.") from None
                self.text.setdefault(stack, {})[version] = body
        self._needs: dict[tuple[str, str], set[str]] = {}
        self.state = State(self.case.root.state)
        self.verdicts = self._first_verdicts()

    # Lookups

    def token(self, stack: str, logical: str) -> str:
        return logical if stack == self.case.root.name else f"{stack}.{logical}"

    def body(self, r: Resource, version: str = "old") -> dict:
        return getattr(self, version).get(r.stack, {}).get("Resources", {}).get(r.logical, {})

    def _first_verdicts(self) -> dict[str, rules.Verdict]:
        failed = [r for r in self.case.resources.values() if r.rollback == "failed"]
        gone: dict[str, str] = {}
        for r in failed:
            if rules.failed_verdict(r, self.case, self.body(r), {}).kind == "gone":
                gone[r.physical] = r.logical
        return {r.token: rules.failed_verdict(r, self.case, self.body(r), gone) for r in failed}

    def open_failures(self) -> dict[str, rules.Verdict]:
        """Resources AWS would accept in the skip list now, with the reason they failed."""
        settled = self.state.done | set(self.state.skipped)
        return {t: v for t, v in self.verdicts.items() if t not in settled}

    def red(self) -> list[dict]:
        if self.state.status != FAILED_STATE:
            return []
        rows, failures = [], self.open_failures()
        for r in self.case.resources.values():
            if r.token in failures:
                verdict = failures[r.token]
                if verdict.kind == "echo" and self._child_settled(r):
                    continue
            elif r.status == "UPDATE_FAILED" and r.token not in self.state.done and r.token not in self.state.skipped:
                verdict = rules.untouched_verdict(r)
            else:
                continue
            rows.append({
                "token": r.token, "stack": r.stack, "logical": r.logical, "type": r.type, "physical": r.physical,
                "reason": self.state.late.get(r.token, r.reason), "kind": verdict.kind, "action": verdict.action,
                "why": verdict.why, "how": verdict.how, "check": verdict.check,
                "skippable": r.token in failures and verdict.kind not in ("echo", "no_events"),
                "changes": self.changes(r),
            })
        order = {a: i for i, a in enumerate(rules.ACTIONS)}
        return sorted(rows, key=lambda x: (order[x["action"]], x["type"] == STACK))

    def _child_settled(self, r: Resource) -> bool:
        child = events.child_name(r)
        return not any(self.case.resources[t].stack == child for t in self.open_failures())

    def changes(self, r: Resource) -> list[dict]:
        old, new = self.body(r), self.body(r, "new")
        if not old or not new:
            return []
        return [{"setting": k, "old": template.show(a), "new": template.show(b)}
                for k, (a, b) in template.differences(old, new).items()]

    # What depends on what, across nested stacks

    def _resolve(self, stack: str, name: str, attribute: str, version: str, depth: int = 0) -> set[str]:
        tree = getattr(self, version).get(stack, {})
        if depth > 20:
            return set()
        body = tree.get("Resources", {}).get(name)
        if body is not None:
            token = self.token(stack, name)
            r = self.case.resources.get(token)
            if body.get("Type") == STACK and r and attribute.startswith("Outputs."):
                child = events.child_name(r)
                output = getattr(self, version).get(child, {}).get("Outputs", {}).get(attribute[8:], {})
                return set().union(*(self._resolve(child, n, a, version, depth + 1)
                                     for n, a in template.pointers(output)))
            return {token}
        info = self.case.stacks.get(stack)
        if name in tree.get("Parameters", {}) and info and info.parent:
            caller = getattr(self, version).get(info.parent, {}).get("Resources", {}).get(info.logical, {})
            passed = caller.get("Properties", {}).get("Parameters", {})
            value = passed.get(name) if isinstance(passed, dict) else None
            return set().union(*(self._resolve(info.parent, n, a, version, depth + 1)
                                 for n, a in template.pointers(value)))
        return set()

    def needs(self, r: Resource, version: str) -> set[str]:
        key = (r.token, version)
        if key not in self._needs:
            self._needs[key] = set().union(*(self._resolve(r.stack, n, a, version)
                                             for n, a in template.pointers(self.body(r, version))))
        return self._needs[key]

    def needs_all(self, r: Resource) -> set[str]:
        if (r.token, "all") in self._needs:
            return self._needs[r.token, "all"]
        seen, queue = set(), [r.token]
        while queue:
            current = self.case.resources.get(queue.pop())
            if current:
                fresh = (self.needs(current, "old") | self.needs(current, "new")) - seen
                seen |= fresh
                queue += fresh
        self._needs[r.token, "all"] = seen - {r.token}
        return self._needs[r.token, "all"]

    # The dry run

    def _refusals(self, skip: list[str]) -> list[dict]:
        errors, failures = [], self.open_failures()
        for t in skip:
            r = self.case.resources.get(t)
            if r is None:
                head, _, logical = t.partition(".")
                parent = self.case.resources.get(head)
                if logical and parent and parent.type == STACK:
                    why = (f"{head} is the logical ID of the nested stack. AWS wants the stack's own name: "
                           f"{events.child_name(parent)}.{logical}")
                else:
                    why = "No such resource in this update."
            elif t in self.state.skipped or t in self.state.done:
                why = "It is no longer in UPDATE_FAILED, so it cannot be named again."
            elif t not in failures:
                why = ("Its change was cancelled. AWS only accepts resources whose own rollback failed."
                       if "cancelled" in (r.rollback, r.forward) else
                       "Its rollback has not failed. AWS only accepts resources whose own rollback failed.")
            elif failures[t].kind in ("echo", "no_events"):
                why = "A nested stack can only be skipped after it was deleted. Name the resources inside it instead."
            else:
                continue
            errors.append({"token": t, "why": why})
        return errors

    def _will_fail_next(self, skipped: list[str]) -> dict[str, tuple[str, str]]:
        """Resources that still have to be rolled back and whose old settings point to something deleted."""
        gone = {t: self.verdicts[t].missing for t in skipped if self.verdicts[t].kind == "gone"}
        out = {}
        for r in self.case.resources.values():
            if r.token in self.verdicts or r.token in self.state.done or not r.forward or r.rollback == "done":
                continue
            for t in sorted(self.needs(r, "old") & set(gone)):
                out[r.token] = (self.case.resources[t].logical, gone[t])
        return out

    def attempt(self, skip: list[str], done: list[str]) -> dict:
        skip = list(dict.fromkeys(skip))
        out = {"skip": skip, "status": "REFUSED", "errors": [], "failed": [], "command": runbook.command(self.case, skip)}
        if self.state.status != FAILED_STATE:
            out["errors"] = [{"token": self.case.root.name, "why": f"The stack is in {self.state.status}."}]
        elif self.case.root.by_parent:
            out["errors"] = [{"token": self.case.root.name, "why": "This is a nested stack. Run it on the parent stack."}]
        else:
            out["errors"] = self._refusals(skip)
        if out["errors"]:
            return out
        failures = self.open_failures()
        settled = [t for t, v in failures.items() if t in done and t not in skip and v.action != "skip"
                   and v.kind != "no_events"]
        still = {t: v for t, v in failures.items() if t not in skip and t not in settled and v.kind != "echo"}
        late = self._will_fail_next([*self.state.skipped, *skip])
        self.state.skipped += skip
        self.state.done |= set(settled)
        out["failed"] = [{"token": t, "why": v.why} for t, v in still.items()]
        for t, (logical, missing) in late.items():
            self.state.late[t] = f"Predicted: {missing} does not exist"
            self.verdicts[t] = rules.Verdict(
                "follows_gone", "skip", f"It needs {logical}, which was deleted.",
                f"Skip it as well. It is repaired by the next deploy, once {logical} exists again.", missing=missing)
            out["failed"].append({"token": t, "why": self.verdicts[t].why})
        out["status"] = self.state.status = FAILED_STATE if out["failed"] else DONE_STATE
        return out

    # The plan and its alternatives

    def plan(self) -> dict:
        rows = self.red()
        by = {a: [r["token"] for r in rows if r["action"] == a] for a in rules.ACTIONS}
        late = sorted(self._will_fail_next([*self.state.skipped, *by["skip"]]))
        return by | {
            "next_failures": late, "red": len(rows),
            "complete": not (by["decide"] or self.case.missing_children or self.case.root.by_parent),
        }

    def fork(self) -> "Engine":
        other = object.__new__(Engine)
        other.__dict__ = self.__dict__ | {
            "verdicts": dict(self.verdicts),
            "state": State(self.state.status, [*self.state.skipped], {*self.state.done}, dict(self.state.late))}
        return other

    def options(self) -> list[dict]:
        rows = self.red()
        everything = [r["token"] for r in rows]
        allowed = [r["token"] for r in rows if r["skippable"]]
        plan, out = self.plan(), []

        def row(key, title, result, text, count=None):
            out.append({"id": key, "title": title, "result": result, "text": text, "out_of_line": count})

        a = self.fork().attempt([], [])
        n = len(a["failed"])
        row("nothing", "Press continue again, skip nothing", a["status"],
            f"{n} resource{'s fail' if n > 1 else ' fails'} again for the same reason."
            if n else "The rollback has nothing left to fail on.")
        if len(allowed) < len(everything):
            a = self.fork().attempt(everything, [])
            row("all_red", f"Skip all {len(everything)} red resources", a["status"],
                f"AWS refuses the whole call because of {len(a['errors'])} of them.")
        if allowed and allowed != plan["skip"]:
            f = self.fork()
            a = f.attempt(allowed, [])
            extra = len(set(allowed) - set(plan["skip"]))
            row("all_allowed", f"Skip all that AWS allows ({len(allowed)})", a["status"],
                f"{extra} of them could still be put back. Every resource you skip stays on the new release and has to be "
                "corrected in the template.", len(f.state.skipped))
        row("delete", "Delete the stack and build it again", "DATA AT RISK", self._delete_text())
        f, later, rounds = self.fork(), "", 0
        if plan["complete"]:
            while f.state.status == FAILED_STATE and rounds < 6:
                p = f.plan()
                f.attempt(p["skip"], [*p["repair"], *p["wait"]])
                rounds += 1
                if rounds > 1:
                    later += f", then skip {len(p['skip'])} more in round {rounds}"
            steps = [f"{word} {len(plan[action])}" for action, word in (("repair", "repair"), ("wait", "wait for"),
                                                                        ("skip", "skip")) if plan[action]]
            text = ", ".join(steps + ([] if plan["skip"] else ["skip nothing"])) + later
            row("plan", "The plan", f.state.status, text[0].upper() + text[1:] + ".", len(f.state.skipped))
        else:
            row("plan", "The plan", "NOT READY", "Some failures still need a person to look at them.")
        return out

    def _delete_text(self) -> str:
        lost, kept = [], []
        for tree in self.old.values():
            for name, body in tree["Resources"].items():
                if body["Type"] not in HOLDS_DATA:
                    continue
                default = "Snapshot" if body["Type"] == "AWS::RDS::DBCluster" or (
                    body["Type"] == "AWS::RDS::DBInstance"
                    and "DBClusterIdentifier" not in body.get("Properties", {})) else "Delete"
                policy = body.get("DeletionPolicy", default)
                if policy in ("Retain", "RetainExceptOnCreate"):
                    kept.append(name)
                else:
                    lost.append(f"{name} ({'only a snapshot stays' if policy == 'Snapshot' else 'deleted'})")
        if not self.old:
            return "Without the templates nobody can say which data has a deletion policy. Do not try it."
        return (f"Takes the service down and removes {', '.join(lost) or 'no data store'}."
                + (f" Kept: {', '.join(kept)}." if kept else ""))

    def blind_spots(self) -> list[dict]:
        return [{"text": f"Without the template of {r.stack} from before the update, the app cannot see which other resources "
                         f"point to {r.logical}. Those will fail in the next round."}
                for t in self.open_failures() if self.verdicts[t].kind == "gone"
                for r in [self.case.resources[t]] if r.stack not in self.old]

    # After the rollback

    def live_known(self, r: Resource) -> bool:
        return r.forward == "complete" and self.verdicts[r.token].kind not in ("gone", "stack_deleted")

    def after(self) -> dict:
        skipped = [self.case.resources[t] for t in self.state.skipped]
        runs = []
        for r in self.case.resources.values():
            if r.type == STACK or not r.forward:
                continue
            if r.token in self.state.skipped:
                gone = self.verdicts[r.token].kind == "gone"
                now = "gone" if gone else "new" if r.forward == "complete" else "unclear"
            else:
                now = "removed" if r.forward == "created" and not r.replaced else "old"
            runs.append({"token": r.token, "logical": r.logical, "type": r.type, "runs": now, "changes": self.changes(r)})
        order = ["gone", "unclear", "new", "removed", "old"]
        runs.sort(key=lambda x: order.index(x["runs"]))
        return {
            "runs": runs, "risks": self._risks(skipped), "patches": self._patches(skipped),
            "out_of_line": [{"token": r.token, "kind": self.verdicts[r.token].kind,
                             "how": self.verdicts[r.token].how} for r in skipped],
        }

    def _risks(self, skipped: list[Resource]) -> list[str]:
        out, names = [], {r.token for r in skipped}
        touched = [r for r in self.case.resources.values() if r.forward and r.type != STACK and r.token not in names]
        for s in skipped:
            if not self.live_known(s):
                if self.verdicts[s.token].kind != "gone":
                    out.append(f"{s.logical}: the events do not show how much of the change landed. Run drift detection on "
                               f"{s.stack}.")
                continue
            changed = ", ".join(f"{c['setting']} {c['old']} → {c['new']}" for c in self.changes(s)) or "its new settings"
            users = [r.logical for r in touched if r.type in RUNS_CODE and s.token in self.needs_all(r)]
            if users:
                verb = "goes" if len(users) == 1 else "go"
                out.append(f"{' and '.join(users)} {verb} back to the old release but will talk to {s.logical} on the new "
                           f"one ({changed}). Check that the old release works with it.")
            if s.type in RUNS_CODE:
                out.append(f"{s.logical} stays on the new release ({changed}) while everything around it returns to the "
                           "old one.")
            for t in sorted(self.needs(s, "new")):
                d = self.case.resources.get(t)
                if d and d.replaced and d.token not in names and d.new_physical != d.physical:
                    out.append(f"{s.logical} still uses the new {d.logical}, {d.new_physical}. The clean-up will try to "
                               "delete it. If AWS refuses because it is in use, it stays behind outside the stack: remove "
                               "it by hand after the next deploy.")
        return out

    def _renames(self, stack: str, skipped: list[Resource]) -> dict[str, str]:
        out, taken = {}, set(self.old.get(stack, {}).get("Resources", {}))
        for r in skipped:
            if r.stack == stack and self.verdicts[r.token].kind == "gone":
                n = 2
                while f"{r.logical}V{n}" in taken:
                    n += 1
                out[r.logical] = f"{r.logical}V{n}"
        return out

    def _replaced(self, stack: str) -> set[str]:
        return {r.logical for r in self.case.resources.values() if r.stack == stack and r.replaced}

    def _patches(self, skipped: list[Resource]) -> list[dict]:
        out = []
        for stack in dict.fromkeys(r.stack for r in skipped):
            texts = self.text.get(stack, {})
            if set(texts) != {"before", "attempted"}:
                out.append({"stack": stack, "text": None, "diff": "", "note": "Add both templates of this stack to get "
                            "the correction."})
                continue
            live = [r.logical for r in skipped if r.stack == stack and self.live_known(r)]
            copies = reconcile.copies_needed(self.old[stack], self.new[stack], live, self._replaced(stack))
            renames = self._renames(stack, skipped)
            if not copies and not renames:
                out.append({"stack": stack, "text": None, "diff": "", "note": "Both templates are the same here, so the "
                            "change came from a stack parameter. Keep that parameter at the value that runs now."})
                continue
            text = reconcile.build(texts["before"], texts["attempted"], copies, renames)
            note = "" if text else "This template could not be rewritten safely. Change by hand: " + ", ".join(
                [n for _, n in copies] + [f"{a} to {b}" for a, b in renames.items()]) + "."
            out.append({"stack": stack, "text": text, "note": note,
                        "diff": reconcile.diff(texts["before"], text, stack) if text else ""})
        return out

    def check_deploy(self, candidates: dict[str, str]) -> dict:
        problems, notes = [], []
        skipped = [self.case.resources[t] for t in self.state.skipped]
        for stack in dict.fromkeys(r.stack for r in skipped):
            if stack not in self.old or stack not in self.new:
                notes.append(f"{stack}: both templates are needed to compare.")
                continue
            raw = candidates.get(stack) or self.text[stack]["before"]
            try:
                tree = template.parse(raw)
            except InputError as err:
                raise InputError(f"Next template of {stack}: {err}.") from None
            mine = [r for r in skipped if r.stack == stack]
            for r in mine:
                self._check_one(r, tree, raw, problems, notes)
            known = {*tree["Resources"], *tree.get("Parameters", {})}
            for name, body in tree["Resources"].items():
                for ref in sorted(template.references(body) - known):
                    problems.append({"token": self.token(stack, name), "setting": "reference", "template": ref,
                                     "running": "", "why": f"{name} points to {ref}, which is not in this template."})
        unknown = any("needed to compare" in n for n in notes)
        return {"clear": not problems and not unknown, "problems": problems, "notes": notes}

    def _check_one(self, r: Resource, tree: dict, raw: str, problems: list, notes: list) -> None:
        verdict = self.verdicts[r.token]
        body = tree["Resources"].get(r.logical)
        if verdict.kind == "gone":
            if body is not None:
                problems.append({"token": r.token, "setting": "logical ID", "template": r.logical, "running": "deleted",
                                 "why": f"CloudFormation still believes {r.physical} exists and would try to change it. "
                                        "Under a new logical ID it is created again."})
            return
        if verdict.kind == "gone_reference" and verdict.missing in raw:
            problems.append({"token": r.token, "setting": "reference", "template": verdict.missing, "running": "deleted",
                             "why": f"The template still names {verdict.missing}."})
        if not self.live_known(r):
            notes.append(f"{r.logical}: how much of the change landed is not in the events. Run drift detection first.")
            return
        if body is None:
            notes.append(f"{r.logical} is no longer in the template, so the next deploy deletes it.")
            return
        partners = [self.case.resources[t] for t in sorted(self.needs(r, "new"))
                    if t in self.case.resources and self.case.resources[t].replaced
                    and self.case.resources[t].stack == r.stack]
        if not self.changes(r):
            notes.append(f"{r.logical}: the template did not change, so the new value came from a stack parameter. Keep that "
                         "parameter at the value that runs now.")
        for x in [r, *partners]:
            settings = template.flat(tree["Resources"].get(x.logical, {}).get("Properties", {}))
            for key, (old, new) in template.differences(self.body(x), self.body(x, "new")).items():
                have = settings.get(key)
                if have == new:
                    continue
                if x is not r:
                    why = f"{r.logical} runs on the new {x.logical}."
                elif have == old:
                    why = "The template asks for the state you could not go back to."
                else:
                    why = "This is a further change. First deploy the value that runs now, then make this change on its own."
                problems.append({"token": x.token, "setting": key, "template": template.show(have),
                                 "running": template.show(new), "why": why})


def _replay(text: str, templates: dict, rounds: list[dict]) -> tuple[Engine, list[dict]]:
    engine, log = Engine(text, templates), []
    for r in rounds:
        log.append(engine.attempt(list(r.get("skip", [])), list(r.get("done", []))))
    return engine, log


def _advice(status: str) -> str:
    if status in ADVICE:
        return ADVICE[status]
    if status == "UPDATE_IN_PROGRESS":
        return "The update is still running. Wait, or stop it with `aws cloudformation cancel-update-stack`."
    if status.endswith("IN_PROGRESS"):
        return "CloudFormation is still working. Wait until it stops, then fetch the events again."
    return f"The stack is in {status}. This tool only plans the way out of {FAILED_STATE}."


def _warnings(case: Case) -> list[dict]:
    out = []
    fetch = "aws cloudformation describe-stack-events --output json --stack-name "
    if case.root.by_parent:
        out.append({"text": f"{case.root.name} is a nested stack. The rollback can only be continued on its parent stack. "
                            "Fetch the parent's events and add them."})
    for logical in case.missing_children:
        name = events.child_name(next(r for r in case.resources.values() if r.logical == logical and r.type == STACK))
        out.append({"text": f"The nested stack {logical} failed, but its events are missing. The real cause is in there.",
                    "command": fetch + (name or "NAME_OF_THE_NESTED_STACK")})
    if case.truncated:
        out.append({"text": "The start of the update is not in these events, so the first cause may be missing."})
    for r in case.resources.values():
        if r.maybe_skipped:
            out.append({"text": f"{r.token} went from failed to complete without a new try. It looks like somebody already "
                                "skipped it: compare it with the template too."})
    return out


def analyse(text: str, templates: dict, rounds: list[dict], draft: dict | None = None) -> dict:
    engine, log = _replay(text, templates, rounds)
    case, status = engine.case, engine.state.status
    failed, cause = status == FAILED_STATE, case.cause
    rows, plan = engine.red(), engine.plan() if failed else None
    if draft and "skip" in draft:
        skip = list(draft["skip"])
    elif log and log[-1]["status"] == "REFUSED":
        skip = log[-1]["skip"]
    else:
        skip = plan["skip"] if plan else []
    return {
        "stack": case.root.name, "region": case.region, "state": status, "started": case.started, "stopped": case.stopped,
        "attempts": case.attempts, "stacks": list(case.stacks), "templates": sorted(set(engine.old) & set(engine.new)),
        "cause": cause and {"stack": cause.stack, "logical": cause.logical, "type": cause.type, "reason": case.cause_reason},
        "warnings": _warnings(case) + engine.blind_spots(), "red": rows, "plan": plan, "rounds": log,
        "advice": "" if failed or log else _advice(status),
        "command": runbook.command(case, skip) if failed else "",
        "runbook": runbook.script(case, rows, skip) if failed else "",
        "options": engine.options() if failed else [],
        "after": engine.after() if log and status == DONE_STATE else None,
    }


def check_next_deploy(text: str, templates: dict, rounds: list[dict], candidates: dict[str, str]) -> dict:
    engine, _ = _replay(text, templates, rounds)
    if engine.state.status != DONE_STATE:
        raise InputError("Finish the rollback first. AWS accepts no update before that.")
    return engine.check_deploy(candidates)
