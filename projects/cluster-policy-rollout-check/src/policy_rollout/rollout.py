"""Decides, for each workspace, whether the plan may go out, and by which safe route."""

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from .fixes import apply_fix, clean_value, libraries, monthly_saving, node_notes, suggest
from .matcher import start_budget
from .plan import AccessChange, BadPlan, Plan, PolicyChange, read_plan
from .rules import PASS, REFUSED, UNKNOWN, judge
from .schedule import timing
from .transition import widen

ROUTES = ("as_is", "fix_first", "override", "hold")


class BadInput(ValueError):
    pass


@dataclass
class Workspace:
    unit: str
    plan: Any
    jobs: list
    team: str = ""
    production: bool = True
    clusters: list = field(default_factory=list)
    groups: dict = field(default_factory=dict)
    node_hours: dict = field(default_factory=dict)


def _dicts(x: Any) -> list[dict]:
    return [i for i in x if isinstance(i, dict)] if isinstance(x, list) else []


def holds(entries: list[dict], who: str, groups: dict) -> bool | None:
    """May this identity use the policy? None when a listed group is not in the files."""
    member = {who}
    grew = True
    while grew:
        more = {g for g, people in groups.items() if isinstance(people, list) and member & {str(p) for p in people}}
        grew = not more <= member
        member |= more
    if "admins" in member:
        return True
    unknown = False
    for e in entries:
        named = e.get("user_name") or e.get("service_principal_name")
        group = e.get("group_name")
        if (named and named == who) or (group and group in member):
            return True
        unknown |= bool(group) and group not in groups
    return None if unknown else False


def runs_as(job: dict) -> str:
    """Empty when the file does not say. The creator is no answer: a job can run as somebody else."""
    box = job.get("settings", {}).get("run_as") or job.get("run_as")
    if isinstance(box, dict) and (name := box.get("service_principal_name") or box.get("user_name")):
        return str(name)
    return str(job.get("run_as_user_name") or "")


def compute(job: dict, clusters: list[dict]) -> list[tuple[str, str, dict | None]]:
    """(cluster key, kind, spec) for each cluster the job starts or uses."""
    settings, out = job.get("settings", {}), []
    for box in _dicts(settings.get("job_clusters")):
        if isinstance(box.get("new_cluster"), dict):
            out.append((str(box.get("job_cluster_key", "")), "job", box["new_cluster"]))
    tasks = _dicts(settings.get("tasks")) or [settings]
    for task in tasks:
        inner = task.get("for_each_task")
        if isinstance(inner, dict) and isinstance(inner.get("task"), dict):
            task = inner["task"]
        key = f"task:{task.get('task_key', 'main')}"
        if isinstance(task.get("new_cluster"), dict):
            out.append((key, "job", task["new_cluster"]))
        elif cluster_id := task.get("existing_cluster_id"):
            spec = next((c for c in clusters if c.get("cluster_id") == cluster_id), None)
            out.append((key, "all-purpose", spec or {"cluster_id": cluster_id}))
    return out


def patch_settings(settings: dict, specs: dict[str, dict]) -> dict:
    """The part of the job settings to send. The Jobs API replaces a job cluster or a task as a whole, by its key."""
    out: dict[str, Any] = {}
    boxes = [
        box | {"new_cluster": specs[key]}
        for box in _dicts(settings.get("job_clusters"))
        if (key := str(box.get("job_cluster_key", ""))) in specs
    ]
    if boxes:
        out["job_clusters"] = boxes
    for task in _dicts(settings.get("tasks")):
        loop = task.get("for_each_task")
        inner = loop["task"] if isinstance(loop, dict) and isinstance(loop.get("task"), dict) else task
        if (key := f"task:{inner.get('task_key', 'main')}") in specs:
            new = inner | {"new_cluster": specs[key]}
            out.setdefault("tasks", []).append(new if inner is task else task | {"for_each_task": loop | {"task": new}})
    if not out and "task:main" in specs:
        out["new_cluster"] = specs["task:main"]
    return out


@dataclass
class After:
    """One policy as it will be: its rules, or the reason why a job can no longer use it."""

    change: PolicyChange
    rules: dict | None
    gone: str = ""
    unknown: str = ""


def _after(change: PolicyChange, moved: bool, override: dict) -> After:
    if change.action == "delete" and not (change.renamed_to and moved):
        if change.renamed_to:
            why = "Terraform deletes this policy and makes a new one with a new id. The job still asks for the old id."
        else:
            why = "Terraform deletes this policy, and the job still asks for it."
        return After(change, None, gone=why)
    if change.action == "replace":
        cause = f" because {', '.join(change.forced_by)} changes" if change.forced_by else ""
        return After(change, None, gone=f"Terraform replaces this policy{cause}. The new one has a new id.")
    if change.after is None:
        return After(change, None, unknown=change.unknown or "The new definition is not in the plan.")
    return After(change, change.after | override.get(change.policy_id, {}))


def _finding(cluster: str, path: str, state: str, kind: str, reason: str, **more: Any) -> dict:
    return {"cluster": cluster, "path": path, "state": state, "kind": kind, "reason": reason, "already": False, **more}


def _check_cluster(after: After, key: str, kind: str, spec: dict) -> list[dict]:
    if after.gone:
        if kind == "all-purpose":
            why = "Its policy is deleted. A cluster like this can still run but can no longer be edited."
            return [_finding(key, "policy_id", UNKNOWN, "reference", why)]
        return [_finding(key, "policy_id", REFUSED, "reference", after.gone, value=spec.get("policy_id"))]
    if after.unknown:
        return [_finding(key, "definition", UNKNOWN, "rule", after.unknown)]
    old = after.change.before
    before = {v.path: v.state for v in judge(old, spec, kind)} if old is not None else {}
    out = []
    for v in judge(after.rules, spec, kind):
        if v.state == PASS or (v.state == UNKNOWN and old is not None and old.get(v.rule_path) == v.rule):
            continue
        state, reason = v.state, v.reason
        if state == REFUSED and kind == "all-purpose":
            state, reason = UNKNOWN, f"{reason} A running cluster goes on. Its next start is not certain."
        out.append(
            _finding(
                key, v.path, state, "rule", reason,
                value=v.value, rule=v.rule, rule_path=v.rule_path, old_rule=(old or {}).get(v.rule_path),
                already=v.state == REFUSED and before.get(v.path) == REFUSED, policy_id=after.change.policy_id,
            )
        )  # fmt: skip
    return out


class Unit:
    """One workspace: its plan, its jobs and what the visitor decided."""

    def __init__(self, ws: Workspace, decision: dict, apply_at: datetime, node_types: dict):
        self.ws, self.node_types, self.decision = ws, node_types, decision
        self.plan: Plan = read_plan(ws.plan)
        self.moved = decision.get("moved") is True
        self.keep_access = decision.get("keep_access") is True
        self.looked = {str(x) for x in decision.get("looked") or []}
        self.jobs = []
        for job in ws.jobs:
            job = job if isinstance(job.get("settings"), dict) else job | {"settings": job}
            clusters = compute(job, ws.clusters)
            self.jobs.append({"raw": job, "clusters": clusters, "time": timing(job["settings"], apply_at)})

    def check(self, job: dict, clusters: list, override: dict | None = None) -> tuple[bool, list[dict]]:
        """(does the plan touch this job, findings)"""
        touched, out, who = False, [], runs_as(job["raw"])
        for key, kind, spec in clusters:
            policy_id = spec.get("policy_id")
            if kind == "all-purpose" and set(spec) == {"cluster_id"}:
                why = f"It runs on the shared cluster {spec['cluster_id']}, which is not in the files."
                out.append(_finding(key, "existing_cluster_id", UNKNOWN, "cluster", why))
                continue
            for change in self.plan.policies:
                if policy_id and change.policy_id == policy_id and change.action != "unchanged":
                    touched = True
                    out += _check_cluster(_after(change, self.moved, override or {}), key, kind, spec)
            for a in self._access():
                if policy_id and a.policy_id == policy_id:
                    touched = touched or a.before != a.after
                    out += self._check_access(a, key, who)
        return touched, out

    def _access(self) -> list[AccessChange]:
        """The access changes that count: none for a policy that goes, the new list for one that moved blocks keep."""
        goes = {p.policy_id for p in self.plan.policies if p.action in ("delete", "replace")}
        kept = {p.policy_id for p in self.plan.policies if p.renamed_to} if self.moved else set()
        out = [a.moved if a.policy_id in kept else a for a in self.plan.access if a.policy_id not in goes - kept]
        return [a for a in out if a is not None]

    def _check_access(self, a: AccessChange, key: str, who: str) -> list[dict]:
        if not who:
            if not a.unknown and (self.keep_access or all(e in a.after for e in a.before)):
                return []
            why = "The plan changes who may use the policy, and the job list does not say who the job runs as."
            return [_finding(key, "access_control", UNKNOWN, "access", why)]
        before = holds(a.before, who, self.ws.groups)
        after = None if a.unknown else holds(a.after + (a.before if self.keep_access else []), who, self.ws.groups)
        if after or (before is False and after is False):
            return []
        if after is None:
            why = f"The files do not show whether {who} may still use the policy."
            return [_finding(key, "access_control", UNKNOWN, "access", why)]
        via = [e.get("group_name") or e.get("service_principal_name") or e.get("user_name") for e in a.before
               if holds([e], who, self.ws.groups)]  # fmt: skip
        why = f"The job runs as {who}, which may use the policy through {', '.join(via)}. The plan takes that away."
        return [_finding(key, "access_control", REFUSED, "access", why, value=who, via=via)]

    # -- one job ------------------------------------------------------------------------------------------------

    def report(self, job: dict) -> dict:
        raw, time = job["raw"], job["time"]
        job_id, settings = str(raw.get("job_id", "")), raw["settings"]
        touched, findings = self.check(job, job["clusters"])
        live = [f for f in findings if f["state"] == REFUSED and not f["already"]]
        if live:
            status = "refused"
        elif any(f["state"] == UNKNOWN for f in findings):
            status = "unknown"
        elif findings:
            status = "already"
        else:
            status = "passes" if touched else "untouched"
        bundle = (settings.get("deployment") or {}).get("kind") == "BUNDLE"
        out = {
            "job_id": job_id,
            "name": str(settings.get("name", job_id)),
            "status": status,
            "paused": time.paused,
            "first": time.first.isoformat() if time.first else None,
            "in_a_day": time.in_a_day,
            "starts": time.words,
            "bundle": bundle,
            "runs_as": runs_as(raw),
            "looked": job_id in self.looked,
            "findings": findings,
            "fix": None,
        }
        if live and all(f["kind"] == "rule" for f in live):
            out["fix"] = self._fix(job, job_id, live, bundle)
        return out

    def _fix(self, job: dict, job_id: str, live: list[dict], bundle: bool) -> dict:
        chosen = (self.decision.get("fixes") or {}).get(job_id) or {}
        typed = chosen.get("values") or {}
        specs = {key: spec for key, _, spec in job["clusters"]}
        settings, values = job["raw"]["settings"], {}
        for f in live:
            libs = libraries(settings, f["cluster"])
            f["suggest"] = suggest(f["rule"], f["path"], specs[f["cluster"]], self.node_types, libs)
            name = f"{f['cluster']}|{f['path']}"
            if name in typed and typed[name] not in ("", None) or (name in typed and f["rule"]["type"] == "forbidden"):
                values.setdefault(f["cluster"], {})[f["path"]] = clean_value(f["rule"], typed[name])
                f["chosen"] = values[f["cluster"]][f["path"]]
        out = {"state": "none", "left": [], "fits_old": None, "old_refuses": [], "notes": [], "saving": None,
               "merged": chosen.get("merged") is True and bundle, "changes": [], "patch": {}}  # fmt: skip
        if not values:
            return out
        fixed = [(k, kind, apply_fix(s, values[k]) if k in values else s) for k, kind, s in job["clusters"]]
        _, after = self.check(job, fixed)
        out["left"] = [
            {"path": f["path"], "reason": f["reason"]} for f in after if f["state"] == REFUSED and not f["already"]
        ]
        out["state"] = "incomplete" if out["left"] else "ready"
        hours = self.ws.node_hours.get(job_id) if isinstance(self.ws.node_hours, dict) else None
        for (key, kind, old), (_, _, new) in zip(job["clusters"], fixed, strict=True):
            if key not in values:
                continue
            out["changes"] += [
                {"cluster": key, "path": f["path"], "from": f.get("value"), "to": f["chosen"]}
                for f in live
                if f["cluster"] == key and "chosen" in f
            ]
            out["notes"] += node_notes(old, new, self.node_types, libraries(settings, key))
            saved = monthly_saving(old, new, self.node_types, hours.get(key) if isinstance(hours, dict) else None)
            if saved is not None:
                out["saving"] = round((out["saving"] or 0) + saved, 2)
            out["old_refuses"] += self._old_refuses(new, kind)
        out["fits_old"] = not out["old_refuses"]
        out["patch"] = patch_settings(settings, {k: s for k, _, s in fixed if k in values})
        return out

    def _old_refuses(self, spec: dict, kind: str) -> list[dict]:
        for p in self.plan.policies:
            if p.policy_id == spec.get("policy_id") and p.action != "unchanged":
                if p.before is None:
                    return [{"path": "definition", "reason": "The old definition cannot be read from the plan."}]
                return [{"path": v.path, "reason": v.reason} for v in judge(p.before, spec, kind) if v.state != PASS]
        return []

    # -- the workspace ------------------------------------------------------------------------------------------

    def transition(self, jobs: list[dict]) -> dict[str, dict]:
        """policy id -> the rules to widen, and only those that a live job does not pass yet."""
        out: dict[str, dict] = {}
        for job in jobs:
            for f in job["findings"]:
                if f["state"] == REFUSED and f["kind"] == "rule" and not f["already"]:
                    wide = widen(f["old_rule"], f["rule"])
                    out.setdefault(f["policy_id"], {})[f["rule_path"]] = wide
        return out

    def result(self) -> dict:
        jobs = [self.report(j) for j in self.jobs]
        refused = [j for j in jobs if j["status"] == "refused" and not j["paused"]]
        unseen = [j for j in jobs if j["status"] == "unknown" and not j["paused"] and not j["looked"]]
        others = [o for o in self.plan.other if o["action"] in ("delete", "replace")]
        why = {r: [] for r in ROUTES}
        for j in unseen:
            for r in ("as_is", "fix_first", "override"):
                why[r].append(f"{j['name']} cannot be judged from the files. Look at it and say so.")
        if others and "other" not in self.looked:
            for r in ("as_is", "fix_first", "override"):
                why[r].append("The plan also deletes or replaces something else. Look at it and say so.")
        for j in refused:
            why["as_is"].append(f"{j['name']} would be refused.")
            why["fix_first"] += self._not_fixed(j)
        override = self.transition(refused)
        why["override"] += self._override_fails(refused, override)
        if not refused:
            why["fix_first"] = why["override"] = ["Nothing is refused, so there is nothing to work around."]
        allowed = [r for r in ROUTES if not why[r]]
        chosen = self.decision.get("route")
        if chosen not in ROUTES:
            chosen = "as_is" if "as_is" in allowed else None
        route = chosen if chosen in allowed else "hold"
        return {
            "unit": self.ws.unit,
            "team": self.ws.team,
            "production": self.ws.production,
            "plan": {"add": self.plan.add, "change": self.plan.change, "destroy": self.plan.destroy},
            "jobs": jobs,
            "counts": {s: sum(j["status"] == s for j in jobs)
                       for s in ("refused", "unknown", "already", "passes", "untouched")},
            "live_refused": len(refused),
            "first": min((j["first"] for j in refused if j["first"]), default=None),
            "runs_in_a_day": sum(j["in_a_day"] or 0 for j in refused),
            "no_time": sum(j["in_a_day"] is None for j in refused),
            "rules": self._rule_changes(override),
            "other": self.plan.other,
            "other_looked": "other" in self.looked,
            "recommended": allowed[0],
            "route": route,
            "asked": chosen,
            "why_not": why,
            "override": override if not why["override"] else {},
            "rename": [{"from": a, "to": b} for p in self.plan.policies for a, b in p.moves],
            "moved": self.moved,
            "lost_access": sorted({v for j in jobs for f in j["findings"] if f["kind"] == "access" and f.get("via")
                                   for v in f["via"]} | (self._kept() if self.keep_access else set())),
            "keep_access": self.keep_access,
            "gaps": self._gaps(),
            "saving": round(sum(j["fix"]["saving"] or 0 for j in jobs if j["fix"] and j["fix"]["state"] == "ready"), 2),
        }  # fmt: skip

    def _kept(self) -> set[str]:
        out = set()
        for a in self._access():
            for e in a.before:
                who = e.get("group_name") or e.get("service_principal_name") or e.get("user_name")
                if who and e not in a.after and not holds(a.after, str(who), {}):
                    out.add(str(who))
        return out

    def _not_fixed(self, j: dict) -> list[str]:
        fix, name = j["fix"], j["name"]
        if fix is None:
            return [f"{name} is refused for a reason that a change to the job does not cure."]
        if fix["state"] == "none":
            return [f"{name} has no fix yet."]
        if fix["state"] == "incomplete":
            return [f"{name} would still be refused on {', '.join(f['path'] for f in fix['left'])}."]
        out = []
        if not fix["fits_old"]:
            paths = ", ".join(f["path"] for f in fix["old_refuses"])
            out.append(f"{name} cannot be fixed first: the policy that is live today refuses the new {paths}.")
        if j["bundle"] and not fix["merged"]:
            out.append(f"{name} is managed by a bundle, and its team has not merged the fix.")
        return out

    def _override_fails(self, refused: list[dict], override: dict) -> list[str]:
        out = [
            f"{j['name']} is refused for a reason that wider rules do not cure."
            for j in refused
            if any(f["kind"] != "rule" and f["state"] == REFUSED for f in j["findings"])
        ]
        if not out:
            for job in self.jobs:
                _, after = self.check(job, job["clusters"], override)
                if not job["time"].paused and any(f["state"] == REFUSED and not f["already"] for f in after):
                    out.append(f"{job['raw']['settings'].get('name')} would be refused even with the wider rules.")
        return out

    def _rule_changes(self, override: dict) -> list[dict]:
        out = []
        renamed = {p.renamed_to for p in self.plan.policies}
        for p in self.plan.policies:
            if p.action == "unchanged" or p.after is None or p.address in renamed:
                continue
            old = p.before or {}
            for path in [*p.after, *(k for k in old if k not in p.after)]:
                if old.get(path) != p.after.get(path):
                    wide = override.get(p.policy_id, {}).get(path)
                    out.append({"policy": p.name, "path": path, "before": old.get(path), "after": p.after.get(path),
                                "wide": wide})  # fmt: skip
        return out

    def _gaps(self) -> list[str]:
        """A worker limit that only looks at autoscale does not bind a cluster of fixed size."""
        out = []
        for job in self.jobs:
            for _, kind, spec in job["clusters"]:
                for p in self.plan.policies:
                    rules = p.after or {}
                    rule = rules.get("autoscale.max_workers") or {}
                    size, cap = spec.get("num_workers"), rule.get("maxValue")
                    if p.policy_id != spec.get("policy_id") or "num_workers" in rules or kind != "job":
                        continue
                    if isinstance(size, int) and isinstance(cap, int | float) and rule.get("isOptional"):
                        if size > cap:
                            name = job["raw"]["settings"].get("name")
                            out.append(
                                f"{name} keeps {size} workers although the new limit is {cap}. The rule covers "
                                "autoscale.max_workers only, and this job has a fixed size. A rule on num_workers "
                                "closes the gap."
                            )
        return out


def check(
    workspaces: list[Workspace],
    decisions: dict,
    apply_at: datetime,
    node_types: dict,
    max_answer: int | None = None,
) -> dict:
    start_budget()
    units, errors, size = [], [], 0
    for ws in workspaces:
        try:
            units.append(Unit(ws, decisions.get(ws.unit) or {}, apply_at, node_types).result())
        except BadPlan as e:
            errors.append({"unit": ws.unit, "error": str(e)})
            continue
        if max_answer is not None:
            for f in (f for j in units[-1]["jobs"] for f in j["findings"]):
                size += 500 + 3 * len(json.dumps([f.get("rule"), f.get("old_rule"), f.get("value")]))
                if size > max_answer:
                    raise BadInput("These files give a very long answer. Send fewer jobs, or use the command line.")
    return {"apply_at": apply_at.isoformat(), "units": units, "errors": errors, "summary": summary(units, errors)}


def summary(units: list[dict], errors: list[dict]) -> dict:
    return {
        "workspaces": len(units) + len(errors),
        "jobs": sum(len(u["jobs"]) for u in units),
        "plan": {k: sum(u["plan"][k] for u in units) for k in ("add", "change", "destroy")},
        "refused": sum(u["live_refused"] for u in units),
        "refused_in": sum(u["live_refused"] > 0 for u in units),
        "first": min((u["first"] for u in units if u["first"]), default=None),
        "runs_in_a_day": sum(u["runs_in_a_day"] for u in units),
        "no_time": sum(u["no_time"] for u in units),
        "ships": sum(u["route"] != "hold" for u in units),
        "held": sum(u["route"] == "hold" for u in units) + len(errors),
    }
