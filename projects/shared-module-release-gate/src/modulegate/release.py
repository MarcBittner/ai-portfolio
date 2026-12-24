"""Turns the plans of every workspace into one decision about the release."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from . import hcl, versions
from .evaluate import UNKNOWN, TfSet, has_unknown
from .plan import (
    CATALOGUE,
    Address,
    Change,
    InputError,
    Instance,
    Module,
    Move,
    Plan,
    Root,
    State,
    plan,
    read_state,
    same_value,
)

# Worst first. The first five stop a release from reaching a workspace.
LEVELS = ("lost", "stops", "fails", "outage", "unknown", "careful", "ok")
BLOCKING = LEVELS[:5]
IDENTITY = {"aws_db_instance": "identifier", "aws_rds_cluster": "cluster_identifier", "aws_s3_bucket": "bucket",
            "aws_efs_file_system": "creation_token", "aws_vpc_security_group_ingress_rule": "cidr_ipv4"}
IN_USE = {"aws_security_group": "a security group", "aws_db_subnet_group": "a subnet group",
          "aws_db_parameter_group": "a parameter group"}


def outcome(change: Change, plan_: Plan) -> tuple[str, str]:
    """What the action does to the real object, judged from the settings AWS holds today (the state)."""
    if change.action in ("no-op", "create"):
        return "ok", ""
    if change.action == "unknown":
        return "unknown", "This tool cannot tell. Run a real plan for this workspace."
    if change.action == "forget":
        return "careful", "Left running, but Terraform no longer manages it."
    if change.action == "update":
        if change.address.type == "aws_db_instance" and any(a.name == "identifier" for a in change.attrs):
            return "careful", "The database gets a new host name. Clients that hold the old one lose the connection."
        return "ok", "Changed in place."
    level, text = _destroyed(change)
    if change.action == "delete" and (twin := _same_name(change, plan_)):
        text += f" {twin} asks for the same name, so its create fails if it runs before the delete ends."
        if level == "careful":
            level = "stops"
    return level, text


def _destroyed(change: Change) -> tuple[str, str]:
    kind = change.address.type
    now: dict[str, Any] = change.before.attributes if change.before else {}
    empty = " An empty one takes its place." if change.action == "replace" else ""
    if kind in ("aws_db_instance", "aws_rds_cluster"):
        if now.get("deletion_protection"):
            return "stops", ("Deletion protection makes AWS refuse the delete. The apply stops half way, "
                             "with its other changes already made.")
        if now.get("replicate_source_db"):
            return "outage", "The read replica is gone until a new one has been built. No data is lost."
        if now.get("skip_final_snapshot"):
            return "lost", "The database is deleted with no final snapshot." + empty
        if not now.get("final_snapshot_identifier"):
            return "stops", "The delete fails: a final snapshot is required and has no name."
        return "lost", (f"The database is deleted. What is left is the snapshot {now['final_snapshot_identifier']}, "
                        "to be restored by hand." + empty)
    if kind == "aws_s3_bucket":
        if now.get("force_destroy"):
            return "lost", "The bucket is deleted with every object in it." + empty
        return "stops", "AWS refuses to delete a bucket that still has objects. The apply stops half way."
    if kind == "aws_ecr_repository":
        if now.get("force_delete"):
            return "lost", "The registry is deleted with every image in it." + empty
        return "stops", "AWS refuses to delete a registry that still has images. The apply stops half way."
    if kind == "aws_kms_key":
        days = now.get("deletion_window_in_days") or 30
        return "lost", f"The key is scheduled for deletion. After {days} days nothing encrypted with it can be read."
    if kind == "aws_cloudwatch_log_group" and now.get("skip_destroy"):
        return "careful", "The log group stays, but Terraform no longer manages it."
    if kind in ("aws_ebs_volume", "aws_efs_file_system", "aws_secretsmanager_secret", "aws_cloudwatch_log_group",
                "aws_sqs_queue"):
        return "lost", "It is deleted with what it holds." + empty
    if kind in IN_USE:
        return "stops", f"AWS refuses to delete {IN_USE[kind]} that is in use. The apply waits, then fails."
    if kind in ("aws_vpc_security_group_ingress_rule", "aws_security_group_rule") and not empty:
        return "outage", "The firewall rule is gone. Clients that came in through it are cut off."
    if kind in CATALOGUE:
        return "careful", "Gone for a moment between the delete and the create." if empty else "Deleted."
    return "unknown", "This tool does not know whether this type holds data."


ADVICE = {
    ("aws_db_instance", "storage_encrypted"): (
        "AWS cannot encrypt a running database. Copy a snapshot with encryption on, restore it, and import the "
        "restored database into this workspace. Until then keep the workspace on its version."),
}


def advice(change: Change) -> str:
    """What to do about a replacement, which no moved block can prevent."""
    forced = [a.name for a in change.attrs if a.effect == "replace"]
    if change.action != "replace" or not forced or outcome(change, Plan())[0] not in BLOCKING:
        return ""
    known = [ADVICE[k] for a in forced if (k := (change.address.type, a)) in ADVICE]
    return known[0] if known else (
        f"No moved block helps here: {' and '.join(forced)} forces the replacement. Keep the old value, "
        "make it an input that defaults to the old value, or hold this workspace.")


def _same_name(change: Change, plan_: Plan) -> Address | None:
    attr = IDENTITY.get(change.address.type, "name")
    name = change.before.attributes.get(attr) if change.before else None
    if not name or attr == "cidr_ipv4":
        return None
    return next((c.address for c in plan_.changes if c.action == "create" and c.address.type == change.address.type
                 and c.config.get(attr) == name), None)


# ---- one workspace


@dataclass
class Workspace:
    name: str
    team: str
    text: str
    state_text: str
    root: Root | None = None
    state: State | None = None
    plan: Plan | None = None
    problem: str = ""

    def read(self):
        try:
            self.root = Root(self.text)
            self.state = read_state(self.state_text, self.root.name)
        except (hcl.HclError, InputError) as e:
            self.root = None
            self.problem = str(e)
        except RecursionError:
            self.root = None
            self.problem = "the text is nested too deeply"

    def level(self) -> str:
        if self.plan is None or self.plan.unknown and not self.plan.errors:
            found = {"unknown"}
        elif self.plan.errors:
            return "fails"
        else:
            found = set()
        if self.plan:
            found |= {outcome(c, self.plan)[0] for c in self.plan.changes}
        return next((x for x in LEVELS if x in found), "ok")

    @property
    def own_change(self) -> bool:
        return bool(self.plan and self.plan.root_moves_used)

    def with_moves(self, moves: list[Move]) -> Root:
        root = Root(self.text)
        root.moved = [*root.moved, *moves]
        return root


# ---- moved blocks


@dataclass
class Fix:
    module: list[Move] = field(default_factory=list)
    workspaces: dict[str, list[Move]] = field(default_factory=dict)
    by_hand: list[str] = field(default_factory=list)
    before: int = 0
    after: int = 0


def pair_up(plan_: Plan) -> tuple[list[tuple[Change, Change]], list[tuple[Change, Change]]]:
    """Matches objects about to be deleted with the ones about to be created in their place.

    Returns certain pairs, which have the same name or the same settings, and pairs that are only the
    last two of their type left over, which a person must confirm."""
    certain, guesses = [], []
    gone = [c for c in plan_.changes if c.action == "delete"]
    new = [c for c in plan_.changes if c.action == "create"]
    for kind in dict.fromkeys(c.address.type for c in gone):
        left = [c for c in gone if c.address.type == kind]
        right = [c for c in new if c.address.type == kind]
        for test in (_same_identity, _same_settings):
            for old in list(left):
                matches = [n for n in right if test(old, n)]
                rivals = [o for o in left if matches and test(o, matches[0])]
                if len(matches) == 1 and len(rivals) == 1:
                    certain.append((old, matches[0]))
                    left.remove(old)
                    right.remove(matches[0])
        if len(left) == len(right) == 1:
            guesses.append((left[0], right[0]))
    return certain, guesses


def _same_identity(old: Change, new: Change) -> bool:
    attr = IDENTITY.get(old.address.type, "name")
    value = new.config.get(attr)
    return isinstance(value, str) and value != "" and old.before is not None and (
        old.before.attributes.get(attr) == value)


def _same_settings(old: Change, new: Change) -> bool:
    known = {k: v for k, v in new.config.items() if not has_unknown(v)}
    return bool(known) and old.before is not None and all(
        k in old.before.attributes and same_value(v, old.before.attributes[k]) for k, v in known.items())


def propose(candidate: Module, plans: dict[str, Plan]) -> Fix:
    fix = Fix()
    pairs = {name: pair_up(p) for name, p in plans.items()}
    whole: dict[tuple[str, str], set] = {}
    single: dict[Address, set[Address]] = {}
    for name, (certain, _) in pairs.items():
        occupied = {c.address.resource for c in plans[name].changes if c.before is not None}
        for old, new in certain:
            a, b = old.address, new.address
            single.setdefault(a, set()).add(b)
            whole.setdefault(a.resource, set()).add(
                b.resource if a.key == b.key and a.resource != b.resource
                and b.resource not in occupied and a.resource not in candidate.resources else None)
    for name, (certain, guesses) in pairs.items():
        for old, new in certain:
            a, b = old.address, new.address
            target = next(iter(whole[a.resource]))
            if len(whole[a.resource]) == 1 and target:
                move, shared = Move(Address(*a.resource), Address(*target)), True
            else:
                move = Move(a, b)
                shared = len(single[a]) == 1 and not _keys_from_caller(candidate, b)
            into = fix.module if shared else fix.workspaces.setdefault(name, [])
            if move not in into:
                into.append(move)
        fix.by_hand += [f"{name}: {o.address} may have become {n.address}, but their settings differ"
                        for o, n in guesses]
    return fix


def _keys_from_caller(module: Module, address: Address) -> bool:
    """True when the instance keys come from the caller's inputs, so no shared moved block can name them."""
    each = module.resources[address.resource].body.attrs.get("for_each")
    return each is not None and any(ref[0] == "var" for ref in module.closure(each))


def moved_text(moves: list[Move], module: str = "") -> str:
    prefix = f"module.{module}." if module else ""
    return "\n".join(f"moved {{\n  from = {prefix}{m.source}\n  to   = {prefix}{m.target}\n}}\n" for m in moves)


# ---- the way back


def state_after(plan_: Plan) -> State:
    out: State = {}
    for c in plan_.changes:
        if c.action in ("delete", "forget"):
            continue
        attributes = dict(c.before.attributes) if c.before else {}
        attributes.update({k: v for k, v in c.config.items() if not has_unknown(v)})
        out[c.address] = Instance(attributes, c.before.secret if c.before else set())
    return out


def back_out(current: Module, candidate: Module, spaces: list[Workspace]) -> dict[str, Any]:
    """After the release is applied, what does pinning the old version again do? And with reversed moves?"""
    reverse = [Move(m.target, m.source) for m in candidate.moved if m not in current.moved]
    shipped = [w for w in spaces if w.plan and w.root and w.level() not in BLOCKING]
    destroys = after = 0
    hit, own, fails = [], {}, []
    patched = Module({})
    patched.__dict__.update(current.__dict__)
    patched.moved = [*current.moved, *reverse]
    for w in shipped:
        state = state_after(w.plan)
        plain, undone = Root(w.text), Root(w.text)
        plain.moved = []
        undone.moved = [Move(m.target, m.source, True) for m in w.root.moved]
        first = plan(current, candidate, plain, state)
        n = first.count("delete", "replace")
        if n:
            destroys += n
            hit.append(w.name)
        if first.errors or first.unknown:
            fails.append(w.name)
        if n and undone.moved:
            own[w.name] = moved_text(undone.moved, w.root.name)
        second = plan(patched, candidate, undone, state)
        after += second.count("delete", "replace")
    return {"checked": len(shipped), "destroys": destroys, "workspaces": hit, "after": after, "fails": fails,
            "module": moved_text(reverse), "own": own}


# ---- the decision


def contract(current: Module, candidate: Module) -> list[str]:
    """Changes to inputs and outputs that can break a caller nobody listed here."""
    out = [f"input {n} was removed" for n in current.variables if n not in candidate.variables]
    for name, block in candidate.variables.items():
        old = current.variables.get(name)
        needed = "default" not in block.body.attrs
        if needed and (old is None or "default" in old.body.attrs):
            out.append(f"input {name} is now required")
        if old and old.body.attrs.get("type") != block.body.attrs.get("type"):
            out.append(f"the type of input {name} changed")
    return out + [f"output {n} was removed" for n in current.outputs if n not in candidate.outputs]


def decide(spaces: list[Workspace], breaks: list[str], base: versions.Version, version: versions.Version) -> dict:
    kind = versions.kind(base, version)
    auto, held, reasons, blocked = [], [], [], []
    for w in spaces:
        level = w.level()
        how, _ = _pickup(w, version)
        if how == "auto":
            auto.append(w.name)
        if how == "auto" and (level in BLOCKING or w.own_change):
            blocked.append(w.name)
        elif level in BLOCKING:
            held.append(w.name)
    worst = {name: next(w for w in spaces if w.name == name) for name in blocked}
    own_only = [n for n, w in worst.items() if w.level() not in BLOCKING]
    bad = [n for n in blocked if n not in own_only]
    if bad:
        reasons.append(f"{_names(bad)} would take it on the next run and {_harm([worst[n] for n in bad])}.")
    if own_only:
        reasons.append(f"{_names(own_only)} must land moved blocks in the same change as the new version, but would "
                       "take it on the next run without them.")
    if not spaces:
        reasons.append("No workspace is listed, so nothing shows what this release does. Add at least one.")
    if breaks and kind != "major":
        reasons.append(f"The contract changes ({'; '.join(breaks)}), which needs a major version.")
    status = "stop" if reasons else "hold" if held else "go"
    if held and status != "stop":
        reasons.append(f"Hold {_names(held)}: it is not safe there yet, and the version rule keeps it away.")
    return {"version": versions.show(version), "kind": kind, "status": status, "auto": auto, "held": held,
            "blocked": blocked, "reasons": reasons}


def _harm(spaces: list[Workspace]) -> str:
    levels = {w.level() for w in spaces}
    parts = [text for level, text in (("lost", "lose data"), ("stops", "stop half way through the apply"),
                                      ("fails", "fail to plan"), ("outage", "lose a running service"),
                                      ("unknown", "do something this tool cannot judge")) if level in levels]
    return " or ".join(parts)


def _names(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _pickup(w: Workspace, version: versions.Version) -> tuple[str, str]:
    if w.root is None:
        return "auto", "its version rule cannot be read, so it counts as accepting the release"
    try:
        return versions.pickup(w.root.source, w.root.version, version)
    except versions.BadVersion as e:
        return "auto", str(e)


def notes(module: str, decision: dict, spaces: list[Workspace], back: dict, version: versions.Version,
          base: str) -> str:
    """The release note for the teams that call the module."""
    old = f"{module} {decision['version']}"
    out = [f"# {old}", ""]
    for w in spaces:
        how, _ = _pickup(w, version)
        if w.name in decision["held"]:
            step = f"do not raise the version yet. With {decision['version']}: {_headline(w)}"
        elif w.own_change:
            n = w.plan.root_moves_used
            step = f"raise the version and add {n} moved block{'s' * (n != 1)} in the same change."
        else:
            step = "nothing to do, the next run takes it." if how == "auto" else "raise the version when it suits you."
        out.append(f"- **{w.name}** ({w.team or 'no team given'}): {step}")
    if back["destroys"] or back["fails"]:
        out += ["", "## Going back", ""]
    if back["destroys"]:
        n = back["destroys"]
        out.append(f"Do not pin {base} again after applying: that would destroy {n} object{'s' * (n != 1)}.")
        if back["module"]:
            out.append(f"Use {back['version']}, which has the moved blocks reversed. "
                       f"That destroys {back['after'] or 'nothing'}.")
        if back["own"]:
            out.append(f"{_names(list(back['own']))} must also reverse their own moved blocks.")
    if back["fails"]:
        out.append(f"{_names(back['fails'])} cannot plan with {base} until the workspace file is changed back too.")
    return "\n".join(out) + "\n"


def _module(files: dict[str, str], which: str) -> Module:
    try:
        return Module(files)
    except hcl.HclError as e:
        raise hcl.HclError(e.message, e.line, f"{which} {e.file}".strip()) from None
    except RecursionError:
        raise InputError(f"the {which} module is nested too deeply") from None


def check(current: dict[str, str], candidate: dict[str, str], base_text: str, version_text: str,
          workspaces: list[dict[str, str]], module: str = "module") -> dict[str, Any]:
    """The whole answer for one candidate. Raises HclError, InputError or BadVersion when it cannot start."""
    base, version = versions.parse(base_text), versions.parse(version_text)
    if version <= base:
        raise versions.BadVersion(f"{version_text} is not newer than {base_text}")
    old, new = _module(current, "current"), _module(candidate, "candidate")
    if not new.resources:
        raise InputError("the candidate module declares no resources")
    spaces = [Workspace(w["name"], w.get("team", ""), w["main"], w["state"]) for w in workspaces]
    for w in spaces:
        w.read()
        if w.root is not None and w.state is not None:
            w.plan = plan(new, old, w.root, w.state)
    readable = {w.name: w for w in spaces if w.plan and w.root and w.state is not None}
    fix = propose(new, {n: w.plan for n, w in readable.items() if not w.plan.errors})
    # The proposal is only offered after it has been planned like any other candidate.
    repaired = Module(candidate)
    repaired.moved = [*repaired.moved, *fix.module]
    for name, w in readable.items():
        fix.before += w.plan.count("delete", "replace")
        root = w.with_moves(fix.workspaces.get(name, []))
        trial = plan(repaired, old, root, w.state)
        fix.after += w.plan.count("delete", "replace") if trial.errors else trial.count("delete", "replace")
    breaks = contract(old, new)
    decision = decide(spaces, breaks, base, version)
    back = {**back_out(old, new, spaces), "version": _back_version(base, version)}
    options = {versions.step(base, k) for k in ("patch", "minor", "major")} | {version}
    return {
        "current_version": base_text,
        "decision": decision,
        "options": [decide(spaces, breaks, base, v) for v in sorted(options)],
        "contract": breaks,
        "workspaces": [_workspace_json(w, version, old) for w in spaces],
        "fix": {
            "module": moved_text(fix.module), "module_count": len(fix.module),
            "workspaces": {n: moved_text(m, readable[n].root.name) for n, m in fix.workspaces.items()},
            "workspace_count": sum(map(len, fix.workspaces.values())),
            "by_hand": fix.by_hand, "destroys_before": fix.before, "destroys_after": fix.after},
        "way_back": back,
        "notes": "" if decision["status"] == "stop" else notes(module, decision, spaces, back, version, base_text),
    }


def _back_version(base: versions.Version, version: versions.Version) -> str:
    patch = versions.step(base, "patch")
    return versions.show(patch if patch != version else versions.step(patch, "patch"))


def _headline(w: Workspace) -> str:
    p = w.plan
    if p is None:
        return w.problem
    if p.errors:
        return f"{p.errors[0].title}: {p.errors[0].detail}."
    texts = {level: text for c in reversed(p.changes) for level, text in [outcome(c, p)]}
    worst = next((x for x in LEVELS if x in texts), "ok")
    if p.unknown and worst not in LEVELS[:4]:
        return f"Not judged, because it uses {p.unknown[0]}."
    if worst != "ok":
        return texts[worst].split(". ")[0].rstrip(".") + "."
    n = p.count("update", "create")
    return f"Nothing destroyed. {n} changed or added." if n else "No changes."


def _workspace_json(w: Workspace, version: versions.Version, old: Module) -> dict[str, Any]:
    how, why = _pickup(w, version)
    out = {"name": w.name, "team": w.team, "pickup": how, "pickup_why": why, "level": w.level(),
           "rule": (w.root.version if w.root else None) or "", "problem": w.problem, "own_change": w.own_change,
           "counts": {}, "changes": [], "errors": [], "unknown": [], "waiting": 0, "headline": _headline(w)}
    if w.plan is None:
        return out
    p = w.plan
    out["counts"] = {a: p.count(a) for a in ("create", "update", "replace", "delete", "unknown")}
    out["moved"] = sum(c.was is not None for c in p.changes)
    out["errors"] = [{"title": e.title, "detail": e.detail} for e in p.errors]
    out["unknown"] = p.unknown
    out["refused"] = [f"{m.source} was not moved: {m.target.type}.{m.target.name} is already in state" for m in p.refused]
    today = Root(w.text)
    today.moved = []
    baseline = plan(old, old, today, w.state or {})
    out["waiting"] = sum(c.action != "no-op" for c in baseline.changes)
    rows = []
    for c in p.changes:
        level, text = outcome(c, p)
        rows.append({
            "address": f"module.{w.root.name}.{c.address}", "action": c.action, "why": c.why, "level": level,
            "outcome": text, "advice": advice(c), "was": f"module.{w.root.name}.{c.was}" if c.was else None,
            "attrs": [{"name": a.name, "before": _show(a.before), "after": _show(a.after), "effect": a.effect,
                       "why": a.why} for a in c.attrs]})
    rows.sort(key=lambda r: (LEVELS.index(r["level"]), r["action"] == "no-op", r["action"] == "create"))
    out["changes"] = rows
    return out


def _show(value: Any) -> str:
    if value is UNKNOWN or has_unknown(value):
        return "(known after apply)"
    text = json.dumps(sorted(value) if isinstance(value, TfSet) and all(isinstance(v, str) for v in value) else value,
                      default=str)
    return text if len(text) <= 120 else text[:117] + "..."
