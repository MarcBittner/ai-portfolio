"""One row per audit source, one cell per thing an assessor tests, and the moves that break each."""

from __future__ import annotations

import copy
import shlex
from dataclasses import dataclass, field

from . import fixes as fixlib
from .facts import Bucket, Facts, PlanError
from .iam import Actor, Target, decide

COLUMNS = [
    ("recorded", "Recorded"),
    ("delivered", "Delivered"),
    ("complete", "Complete"),
    ("locked", "Locked"),
    ("retained", "Retained"),
    ("tamper", "Tamper-proof"),
    ("proof", "Provable"),
]
@dataclass
class Settings:
    principal: str = "platform-admin"
    required_days: int = 2190
    window_day: int = 74
    capacity: float = 8.0
    applied: list[str] = field(default_factory=list)


def principals(facts: Facts) -> list[str]:
    names = [r.name for r in facts.roles.values() if r.account == facts.workload]
    names.sort(key=lambda n: n != "platform-admin")
    return [*names, "account-root"]


class _Tracer:
    def __init__(self, facts: Facts, settings: Settings):
        self.f, self.s = facts, settings
        names = principals(facts)
        name = settings.principal if settings.principal in names else names[0]
        self.principal = name
        number = facts.account_ids[facts.workload]
        if name == "account-root":
            self.actor = Actor(f"arn:aws:iam::{number}:root", facts.workload, is_root=True)
            self.identity, self.identity_unknown = [], False
        else:
            role = facts.roles[name]
            self.actor = Actor(f"arn:aws:iam::{number}:role/{name}", facts.workload)
            self.identity, self.identity_unknown = role.statements, role.unknown

    def arn(self, service: str, account: str, tail: str) -> str:
        number = self.f.account_ids.get(account, "999999999999")
        return f"arn:aws:{service}:us-east-1:{number}:{tail}"

    def move(self, action, what, target, note=None, also=()) -> dict:
        decisions = [decide(a, target, self.actor, self.identity, self.f.scps, self.identity_unknown)
                     for a in (action, *also)]
        worst = next((d for d in decisions if not d.allowed), decisions[0])
        return {
            "action": " + ".join((action, *also)),
            "effect": what,
            "allowed": worst.allowed,
            "unverified": worst.unverified,
            "why": note if note and worst.allowed else worst.why,
        }

    def exemption_moves(self) -> list[dict]:
        """An SCP that spares one role is only as strong as the guard on that role."""
        patterns = dict.fromkeys(
            p for s in self.f.scps if s.effect == "Deny"
            for operator, clauses in s.condition.items() if "Not" in operator and isinstance(clauses, dict)
            for key, value in clauses.items() if key.lower() == "aws:principalarn"
            for p in (value if isinstance(value, list) else [value])
        )
        moves = []
        for pattern in patterns:
            name = str(pattern).split(":role/")[-1]
            arn = self.arn("iam", self.actor.account, "").replace(":us-east-1:", "::") + f"role/{name}"
            if arn == self.actor.arn:
                continue
            target = Target(arn, self.actor.account, owner_only=True)
            tries = [self.move(a, f"take over {name}, which the SCP exempts", target)
                     for a in ("iam:UpdateAssumeRolePolicy", "iam:CreateRole")]
            moves.append(next((m for m in tries if m["allowed"]), tries[0]))
        return moves

    def blocked(self, action, what, why) -> dict:
        return {"action": action, "effect": what, "allowed": False, "unverified": False, "why": why}

    def storage_moves(self, bucket: Bucket, kms: str | None) -> list[dict]:
        objects = Target(f"arn:aws:s3:::{bucket.name}/x", bucket.account, bucket.policy)
        itself = Target(f"arn:aws:s3:::{bucket.name}", bucket.account, bucket.policy)
        covered = bucket.lock_mode == "COMPLIANCE" and bucket.lock_days >= self.s.required_days
        moves = []
        what = f"delete stored records in {bucket.name}"
        if bucket.lock_mode == "COMPLIANCE":
            moves.append(self.blocked("s3:DeleteObjectVersion", what,
                                      f"Compliance mode: S3 refuses everyone, root included, for "
                                      f"{bucket.lock_days} days."))
        elif bucket.lock_mode == "GOVERNANCE":
            moves.append(self.move("s3:DeleteObjectVersion", what, objects,
                                   also=("s3:BypassGovernanceRetention",)))
        else:
            action = "s3:DeleteObjectVersion" if bucket.versioned else "s3:DeleteObject"
            moves.append(self.move(action, what, objects))
        what = f"expire stored records in {bucket.name} with a lifecycle rule"
        if covered:
            moves.append(self.blocked("s3:PutLifecycleConfiguration", what,
                                      "A lifecycle rule cannot remove a version that is still locked."))
        else:
            moves.append(self.move("s3:PutLifecycleConfiguration", what, itself))
        if bucket.lock_mode:
            moves.append(self.move("s3:PutBucketObjectLockConfiguration",
                                   f"weaken the lock that new records get in {bucket.name}", itself))
        if kms and (key := self.f.keys.get(kms)):
            target = Target(self.arn("kms", key.account, f"key/{key.key}"), key.account,
                            _key_policy(self.f, key), owner_only=True, policy_required=True)
            what = f"make records unreadable by destroying {key.key}"
            moves.append(self.move("kms:ScheduleKeyDeletion", what, target))
        return moves

    def trail_moves(self, data: bool) -> list[dict]:
        trail = self.f.trail
        if not trail:
            return []
        t = Target(self.arn("cloudtrail", trail.account, f"trail/{trail.name}"), trail.account,
                   owner_only=True)
        moves = [
            self.move("cloudtrail:StopLogging", "stop the trail", t),
            self.move("cloudtrail:DeleteTrail", "delete the trail", t),
            self.move("cloudtrail:UpdateTrail", "point the trail at another bucket", t),
        ]
        selector = "drop the PHI object events" if data else "drop management events from the trail"
        moves.append(self.move("cloudtrail:PutEventSelectors", selector, t))
        return moves + self.exemption_moves()

    def pipeline_moves(self, group: str, account: str, cluster: str | None) -> list[dict]:
        moves = []
        if cluster:
            t = Target(self.arn("eks", account, f"cluster/{cluster}"), account, owner_only=True)
            moves.append(self.move("eks:UpdateClusterConfig", "turn cluster audit logging off", t))
        g = Target(self.arn("logs", account, f"log-group:{group}:*"), account, owner_only=True)
        moves.append(self.move("logs:PutSubscriptionFilter", "narrow the filter so events are dropped", g))
        moves.append(self.move("logs:DeleteSubscriptionFilter", "cut delivery", g))
        moves.append(self.move("logs:DeleteLogGroup", "delete the log group", g))
        route = self.f.routes.get(group)
        if route and route.stream:
            s = Target(self.arn("firehose", route.stream_account, f"deliverystream/{route.stream}"),
                       route.stream_account, owner_only=True)
            moves.append(self.move("firehose:UpdateDestination", "redirect the delivery stream", s))
            moves.append(self.move("firehose:DeleteDeliveryStream", "delete the delivery stream", s))
        return moves + self.exemption_moves()

    def storage_cells(self, bucket: Bucket | None, destination_known: bool) -> dict:
        req = self.s.required_days
        if bucket is None:
            text = ("Nothing carries these records to a bucket." if destination_known
                    else "The bucket is not in this plan, so it cannot be checked.")
            status = "fail" if destination_known else "unverified"
            return {k: _cell(status, text) for k in ("delivered", "locked", "retained")}
        cells = {"delivered": _cell("pass", f"Routed to s3://{bucket.name}. That the bucket and key "
                                    "policies let the writer in is not checked here.")}
        if bucket.lock_mode == "COMPLIANCE":
            cells["locked"] = _cell("pass", "Object Lock in compliance mode.")
        elif bucket.lock_mode == "GOVERNANCE":
            cells["locked"] = _cell("fail", "Governance mode: anyone holding "
                                    "s3:BypassGovernanceRetention can delete locked records.")
        else:
            cells["locked"] = _cell("fail", f"s3://{bucket.name} has no Object Lock.")
        removed = bucket.expiry_days is not None and max(bucket.expiry_days, bucket.lock_days) < req
        if removed:
            cells["retained"] = _cell("fail", f"A lifecycle rule removes records at "
                                      f"{bucket.expiry_days} days. You require {req}.")
        elif bucket.lock_mode and bucket.lock_days < req:
            cells["retained"] = _cell("fail", f"Object Lock holds records for {bucket.lock_days} days, then "
                                      f"they can be deleted. You require {req}.")
        else:
            cells["retained"] = _cell("pass", f"Nothing in the plan removes records before day {req}.")
        return cells

    def tamper_cell(self, moves: list[dict]) -> dict:
        open_moves = [m for m in moves if m["allowed"]]
        if open_moves:
            names = ", ".join(m["action"] for m in open_moves)
            return _cell("fail", f"{self.principal} can: {names}.")
        if any(m["unverified"] for m in moves):
            return _cell("unverified", "A policy needed to decide this is not in the plan.")
        return _cell("pass", f"Every move traced here is refused for {self.principal}.")

    def storage_evidence(self, bucket: Bucket | None) -> dict:
        name = shlex.quote(bucket.name) if bucket else "BUCKET"
        number = self.f.account_ids[self.f.workload]
        return {
            "locked": f"aws s3api get-object-lock-configuration --bucket {name}",
            "retained": f"aws s3api get-bucket-lifecycle-configuration --bucket {name}",
            "tamper": f"aws s3api get-bucket-policy --bucket {name}\naws organizations "
                      f"list-policies-for-target --target-id {number} --filter SERVICE_CONTROL_POLICY",
        }

    def row(self, rid, label, path, cells, moves, evidence) -> dict:
        if "tamper" not in cells:
            cells["tamper"] = self.tamper_cell(moves)
        if cells["tamper"]["status"] == "pass" and cells["delivered"]["status"] != "pass":
            cells["tamper"] = _cell(cells["delivered"]["status"], "Nothing shows where the records are "
                                    "kept, so nothing shows they are protected.")
        for key, cell in cells.items():
            cell["evidence"] = evidence[key]
        ordered = {k: cells[k] for k, _ in COLUMNS}
        return {"id": rid, "label": label, "path": path, "cells": ordered, "moves": moves}

    def trail_row(self, rid: str, data: bool) -> dict:
        trail = self.f.trail
        label = "PHI object reads and writes" if data else "AWS API calls (management events)"
        if not trail:
            cells = {k: _cell("fail", "There is no CloudTrail trail in the plan.")
                     for k, _ in COLUMNS}
            none = dict.fromkeys(cells, "aws cloudtrail describe-trails")
            return self.row(rid, label, "no trail", cells, [], none)
        bucket = self.f.buckets.get(trail.bucket)
        cells = self.storage_cells(bucket, destination_known=False)
        if not trail.logging:
            cells["recorded"] = _cell("fail", "The trail has logging switched off.")
        elif data:
            missing = [self.f.buckets[b].name for b in self.f.phi
                       if not _selected(trail.data_values, self.f.buckets[b].name)]
            cells["recorded"] = (
                _cell("fail", f"No data event selector covers {', '.join(missing)}. Reads of patient "
                              "objects leave no record.")
                if missing else _cell("pass", "S3 data events cover every bucket tagged PHI.")
            )
        elif trail.management_gap is None:
            cells["recorded"] = _cell("fail", "The event selectors leave out management events. Changes to "
                                      "IAM, KMS and the network leave no record in this trail.")
        else:
            cells["recorded"] = _cell("pass", "The trail is logging.")
        narrow = [] if trail.multi_region else ["other regions"]
        if not data:
            if not trail.global_events:
                narrow.append("IAM and other global services")
            if trail.management_gap:
                narrow.append(trail.management_gap)
        cells["complete"] = (_cell("fail", f"The trail leaves out {' and '.join(narrow)}.")
                             if narrow else _cell("pass", "All regions." if data else
                                                  "All regions, global services and management events."))
        cells["proof"] = (_cell("pass", "Log file validation writes signed digests.") if trail.validation
                          else _cell("fail", "Log file validation is off: nobody can prove that a file "
                                             "was not changed or removed."))
        moves = self.trail_moves(data) + (self.storage_moves(bucket, trail.kms or bucket.kms)
                                          if bucket else [])
        path = f"CloudTrail {trail.name} > s3://{bucket.name}" if bucket else f"CloudTrail {trail.name}"
        name = shlex.quote(trail.name)
        selectors = f"aws cloudtrail get-event-selectors --trail-name {name}"
        status_ = f"aws cloudtrail get-trail-status --name {name}"
        region = f"aws cloudtrail describe-trails --trail-name-list {name}"
        evidence = {
            "recorded": f"{status_}\n{selectors}", "delivered": status_,
            "complete": region if data else f"{region}\n{selectors}",
            "proof": "aws cloudtrail validate-logs --trail-arn TRAIL_ARN --start-time START",
            **self.storage_evidence(bucket),
        }
        return self.row(rid, label, path, cells, moves, evidence)

    def group_row(self, rid: str, label: str, group: str, account: str, cluster=None) -> dict:
        route = self.f.routes.get(group)
        bucket = self.f.buckets.get(route.bucket) if route and route.bucket else None
        cells = self.storage_cells(bucket, destination_known=not (route and route.stream))
        cells["recorded"] = _cell("pass", f"Log group {group} is in the plan. A plan cannot show whether the "
                                  "application writes every event to it.")
        if cluster:
            missing = [t for t in ("audit", "authenticator") if t not in cluster.log_types]
            cells["recorded"] = (
                _cell("fail", f"Cluster log type {', '.join(missing)} is off. Who did what in the "
                              "cluster is never written.")
                if missing else _cell("pass", "Audit and authenticator logs are on.")
            )
        if route is None:
            cells["complete"] = _cell("fail", "No subscription filter: records stay in CloudWatch.")
        elif route.pattern:
            cells["complete"] = _cell("fail", f"Filter pattern {route.pattern} forwards only matching "
                                              "events. The others never reach storage.")
        else:
            cells["complete"] = _cell("pass", "The filter forwards every event.")
        cells["proof"] = (
            _cell("pass", "No digest chain on this path: the compliance lock is the integrity proof.")
            if bucket and bucket.lock_mode == "COMPLIANCE"
            else _cell("fail", "No digest chain and no compliance lock: a changed file looks genuine.")
        )
        moves = self.pipeline_moves(group, account, cluster.name if cluster else None)
        if bucket:
            moves += self.storage_moves(bucket, bucket.kms)
        steps = [group, f"Firehose {route.stream}" if route and route.stream else "no delivery",
                 f"s3://{bucket.name}" if bucket else None]
        name = shlex.quote(group)
        stream = shlex.quote(route.stream) if route and route.stream else "STREAM"
        evidence = {
            "recorded": f"aws eks describe-cluster --name {shlex.quote(cluster.name)} --query cluster.logging"
            if cluster else f"aws logs describe-log-streams --log-group-name {name} --order-by LastEventTime "
                            "--descending --max-items 1",
            "delivered": f"aws firehose describe-delivery-stream --delivery-stream-name {stream}",
            "complete": f"aws logs describe-subscription-filters --log-group-name {name}",
            **self.storage_evidence(bucket),
        }
        evidence["proof"] = evidence["locked"]
        return self.row(rid, label, " > ".join(p for p in steps if p), cells, moves, evidence)

    def rows(self) -> list[dict]:
        rows = [self.trail_row("management", data=False)]
        if self.f.phi:
            rows.append(self.trail_row("s3-data", data=True))
        for c in self.f.clusters:
            group = f"/aws/eks/{c.name}/cluster"
            rows.append(self.group_row(f"eks:{c.name}", f"EKS audit, cluster {c.name}", group,
                                       c.account, c))
        for group in self.f.app_groups:
            rows.append(self.group_row(f"app:{group}", "Application audit events", group,
                                       self.f.log_groups[group].account))
        return rows


def _key_policy(facts: Facts, key) -> list | None:
    # With no policy configured, AWS gives the key one that delegates to the owning account.
    if key.policy == []:
        from .iam import statements

        number = facts.account_ids.get(key.account, "999999999999")
        return statements({"Statement": {"Sid": "default account delegation", "Effect": "Allow",
                                         "Principal": {"AWS": f"arn:aws:iam::{number}:root"},
                                         "Action": "kms:*", "Resource": "*"}}, key.key)
    return key.policy


def _cell(status: str, why: str) -> dict:
    return {"status": status, "why": why}


def _selected(values: list[str], bucket: str) -> bool:
    whole = {"arn:aws:s3", "arn:aws:s3:::", f"arn:aws:s3:::{bucket}/"}
    return any(v in whole for v in values)


def _rows(facts: Facts, settings: Settings) -> list[dict]:
    return _Tracer(facts, settings).rows()


def _passing(rows: list[dict]) -> set[tuple[str, str]]:
    return {(r["id"], k) for r in rows for k, c in r["cells"].items() if c["status"] == "pass"}


def _open_moves(rows: list[dict]) -> set[tuple[str, str]]:
    return {(r["id"], m["action"]) for r in rows for m in r["moves"] if m["allowed"] or m["unverified"]}


def backlog(facts: Facts, settings: Settings) -> list[dict]:
    """Apply every fix in priority order and keep the ones that close something or unblock one."""
    working = copy.deepcopy(facts)
    rows = _rows(working, settings)
    before, opened = _passing(rows), _open_moves(rows)
    items = []
    for fix in fixlib.FIXES:
        snippet = fix.terraform(working, settings)
        old = copy.deepcopy(working)
        fix.apply(working, settings)
        if working == old:
            continue  # the plan already does this
        rows = _rows(working, settings)
        after, still_open = _passing(rows), _open_moves(rows)
        closes = sorted(after - before)
        removed = len({action for _, action in opened - still_open})
        before, opened = after, still_open
        items.append((fix, closes, removed, snippet))
    needed = {d for fix, closes, removed, _ in items if closes or removed for d in fix.needs}
    keep = [item for item in items if item[1] or item[2] or item[0].id in needed]
    present = {item[0].id for item in keep}

    out, sprint, used = [], 1, 0.0
    for fix, closes, removed, snippet in keep:
        # An item bigger than a sprint takes as many sprints as it needs.
        if used and used + fix.days > settings.capacity:
            sprint, used = sprint + 1, 0.0
        used += fix.days
        while used > settings.capacity + 1e-9:
            sprint, used = sprint + 1, used - settings.capacity
        out.append({
            "id": fix.id, "title": fix.title, "days": fix.days, "kind": fix.kind, "sprint": sprint,
            "needs": [d for d in fix.needs if d in present], "tradeoff": fix.tradeoff,
            "terraform": snippet, "closes": [{"row": r, "column": c} for r, c in closes],
            "moves_removed": removed,
            "cost_of_waiting": _cost(fix.kind, sprint, settings),
        })
    return out


def _cost(kind: str, sprint: int, s: Settings) -> str:
    landed = s.window_day + 14 * sprint
    if kind == "lost":
        return (f"{landed} days of the audit window have no such records when sprint {sprint} ends. "
                "They cannot be recreated.")
    if kind == "destroyable":
        return f"Records stay erasable until day {landed}."
    if kind == "stoppable":
        return f"The pipeline can be switched off or redirected until day {landed}."
    return f"Files up to day {landed} can never be proven unchanged."


def trace(facts: Facts, settings: Settings) -> dict:
    known = {f.id: f for f in fixlib.FIXES}
    unknown = [i for i in settings.applied if i not in known]
    if unknown:
        raise PlanError(f"Unknown fix: {unknown[0]}")
    plan = backlog(facts, settings)
    offered = {i["id"]: i for i in plan}
    working = copy.deepcopy(facts)
    applied, ignored = [], []
    for fix in fixlib.FIXES:
        if fix.id not in settings.applied:
            continue
        needs = offered.get(fix.id, {}).get("needs", [])
        if any(d not in applied for d in needs):
            ignored.append(fix.id)
            continue
        fix.apply(working, settings)
        applied.append(fix.id)
    tracer = _Tracer(working, settings)
    rows = tracer.rows()
    return {
        "rows": rows,
        "columns": [{"id": k, "label": v} for k, v in COLUMNS],
        "principal": tracer.principal,
        "principals": principals(facts),
        "backlog": plan,
        "applied": applied,
        "ignored": ignored,
        "notes": facts.notes,
        "verdict": _verdict(rows, plan, applied, tracer.principal, settings),
        "questions": _questions(rows),
    }


def _verdict(rows, plan, applied, principal, settings) -> dict:
    status = {(r["id"], k): c["status"] for r in rows for k, c in r["cells"].items()}
    losing = [r["label"] for r in rows
              if any(status[r["id"], k] == "fail" for k in ("recorded", "delivered", "complete"))]
    erasable = [r["label"] for r in rows if status[r["id"], "tamper"] == "fail"]
    broken = [r for r in rows if any(c["status"] != "pass" for c in r["cells"].values())]
    failing = [r for r in broken if any(c["status"] == "fail" for c in r["cells"].values())]
    ready = not broken
    if ready:
        headline = f"Every traced path holds against {principal} at {settings.required_days} days."
    else:
        counts = [f"{len(failing)} of {len(rows)} audit paths fail"] if failing else []
        if unsure := len(broken) - len(failing):
            counts.append(f"{unsure} of {len(rows)} cannot be checked from this plan")
        headline = f"Not ready for the assessor: {', '.join(counts)}."
    lines = []
    if applied:
        lines.append("Counts only records written after the changes ship. Records lost before that stay "
                     "lost, and files already stored keep their old protection.")
    if losing:
        lines.append(f"Losing records today, day {settings.window_day} of the audit window: "
                     f"{'; '.join(losing)}.")
    if erasable:
        lines.append(f"{principal} can stop or destroy: {'; '.join(erasable)}.")
    todo = [i for i in plan if i["id"] not in applied]
    decision = None
    if todo and not ready:
        first = todo[0]
        reason = {
            "lost": "every day without it is evidence that cannot be recreated",
            "destroyable": "what is already stored can still be erased",
            "stoppable": "the people it records can still switch the pipeline off",
            "unprovable": "the records cannot be shown to be genuine",
        }[first["kind"]]
        when = "next" if applied else "first"
        decision = f"Ship {when}: {first['title']} ({_days(first['days'])}), because {reason}."
    elif not ready:
        decision = "No change in the backlog closes what is left. Select each FAIL or ? to see why."
    return {"ready": ready, "headline": headline, "lines": lines, "decision": decision}


def _days(n: float) -> str:
    return f"{n:g} engineer-day" + ("" if n == 1 else "s")


def _questions(rows: list[dict]) -> list[dict]:
    wanted = [
        ("Who changed an IAM policy last quarter?", "management"),
        ("Who read this patient document?", "s3-data"),
        ("Who ran kubectl exec in a production pod?", "eks:"),
        ("Which user viewed this patient record in the app?", "app:"),
    ]
    out = []
    for question, prefix in wanted:
        match = [r for r in rows if r["id"].startswith(prefix)]
        if not match:
            out.append({"question": question, "answer": "no", "why": "No such source in this plan."})
            continue
        gaps = [c["why"] for r in match for k, c in r["cells"].items()
                if k in ("recorded", "delivered", "complete") and c["status"] != "pass"]
        kept = all(r["cells"]["retained"]["status"] == "pass" for r in match)
        answer = "no" if gaps else "yes" if kept else "for now"
        why = gaps[0] if gaps else match[0]["cells"]["retained"]["why"] if kept else next(
            r["cells"]["retained"]["why"] for r in match if r["cells"]["retained"]["status"] != "pass")
        out.append({"question": question, "answer": answer, "why": why})
    return out
