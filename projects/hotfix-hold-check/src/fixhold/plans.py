"""Builds the ways to ship a fix, judges what the simulator made of each, and picks one."""

import math

from . import merge
from .commands import WORKLOADS, carry_out
from .sim import HOLD, REFRESH, STEP, automated, closed, hpa_range, options, policy_of, start_time_configs

TITLES = {
    "as-is": "Run it now, nothing else",
    "fix-then-git": "Run it now, then merge it",
    "pause-app": "Pause the app, run it, merge it",
    "hold-app": "Hold this one app, run it, merge it",
    "pause-parent": "Pause the parent and the app, run it, merge it",
    "git-first": "Merge it first",
    "own": "Your runbook",
}
LEAST_INVASIVE = ["fix-then-git", "pause-app", "hold-app", "pause-parent"]


def span(seconds):
    if seconds < 60:
        return f"{seconds} s"
    if seconds < 3600:
        m, s = divmod(seconds, 60)
        return f"{m} min" + (f" {s} s" if s and m < 10 else "")
    h, m = divmod(round(seconds / 60), 60)
    return f"{h} h" + (f" {m} min" if m else "")


# What the fix is

def fix_effect(bundle, steps):
    """Runs the fix once on the live objects: ({(object, path): wanted value}, objects after)."""
    after = dict(bundle.live)
    for step in steps:
        carry_out(step, after, bundle.previous)
    fields, before = {}, {}
    for key in {**bundle.live, **after}:
        old, new = bundle.live.get(key), after.get(key)
        if new is None:
            fields[key, ()] = None
        elif old != new:
            diff = merge.changed(old, new)
            for path, (a, b) in diff.items():
                if len(path) > 1 and path[-2] == (path[-1], b) and sum(p[:-1] == path[:-1] for p in diff) > 1:
                    continue  # The name of a new list item, next to its value.
                fields[key, path] = b
                before[key, path] = a
    return fields, before, after


def autoscaler_of(objs, target):
    for key, obj in objs.items():
        to = (obj.get("spec") or {}).get("scaleTargetRef") or {}
        if key[1] == "HorizontalPodAutoscaler" and (to.get("kind"), to.get("name")) == target[1:]:
            return key
    return None


def rewrite(bundle, steps, fields):
    """A command that can work, where the typed one never can. None when the fix is fine as it is."""
    lines, why = [], []
    for step in steps:
        target = next((k for k, p in fields if p == ("spec", "replicas") and k[2] == step.args[0].split("/")[-1]),
                      None) if step.op == "scale" else None
        hpa = autoscaler_of(bundle.live, target) if target else None
        if not hpa:
            lines.append(step.line)
            continue
        n, (low, high) = fields[target, ("spec", "replicas")], hpa_range(bundle.live[hpa])
        now = bundle.hpa_desired.get(hpa, bundle.live[target]["spec"].get("replicas", low))
        low, high = (n, max(n, high)) if n > now else (max(1, min(n, low)), max(1, n))
        ns = bundle.live[hpa]["metadata"].get("namespace")
        lines.append(f"kubectl {f'-n {ns} ' if ns else ''}patch hpa {hpa[2]} --type merge "
                     f"-p '{{\"spec\":{{\"maxReplicas\":{high},\"minReplicas\":{low}}}}}'")
        why.append(f"HorizontalPodAutoscaler {hpa[2]} owns the replica count, so the change belongs in its limits")
    restarted = {s.args[1].split("/")[1] for s in steps if s.is_restart}
    for key in {k for k, _ in fields if k[1] == "ConfigMap"}:
        for w, obj in bundle.live.items():
            template_changed = any(k == w and p[:2] == ("spec", "template") for k, p in fields)
            if w[1] in WORKLOADS and key[2] in start_time_configs(obj) and w[2] not in restarted \
                    and not template_changed:
                ns = obj["metadata"].get("namespace")
                lines.append(f"kubectl {f'-n {ns} ' if ns else ''}rollout restart {w[1].lower()}/{w[2]}")
                why.append(f"{w[1]} {w[2]} reads ConfigMap {key[2]} only when a pod starts")
    return {"fix": "\n".join(lines), "why": ". ".join(why) + "."} if why else None


# Runbooks

def _auto_flags(app):
    auto = automated(app)
    names = (("selfHeal", "--self-heal"), ("prune", "--auto-prune"), ("allowEmpty", "--allow-empty"))
    return "--sync-policy automated" + "".join(f" {flag}" for key, flag in names if auto.get(key))


def runbooks(bundle, cfg, steps, hotfix, gate):
    fix = [s.line for s in steps]
    books = {"as-is": fix}
    if not hotfix:
        return books
    app, name = bundle.app, bundle.app["metadata"]["name"]
    ns = app["metadata"].get("namespace", "argocd")
    review = [f"wait {cfg.review_minutes}m  # review of the hotfix branch"] if cfg.review_minutes else []
    merged_at = cfg.review_minutes * 60 + STEP
    can_sync = gate.allows(merged_at + 6 * STEP, manual=True)
    land = f"argocd app sync {name}" if can_sync else f"argocd app get {name} --refresh"
    merge_it = [*review, "git merge hotfix", land]
    books["fix-then-git"] = fix + merge_it

    auto, parent = policy_of(app) == "auto", bundle.parent
    if auto:
        pause = f"argocd app set {name} --sync-policy none"
        resume = f"argocd app set {name} {_auto_flags(app)}"
        books["pause-app"] = [pause, *fix, *merge_it, resume]
        if cfg.allow_hold:
            books["hold-app"] = [
                f"kubectl -n {ns} annotate application {name} {HOLD}=true", *fix, *review, "git merge hotfix",
                f"kubectl -n {ns} annotate application {name} {REFRESH}=normal {HOLD}-"]
        if parent and policy_of(parent) == "auto":
            root = parent["metadata"]["name"]
            back = [f"argocd app set {root} {_auto_flags(parent)}"]
            if not automated(parent).get("selfHeal"):
                back.insert(0, resume)
            books["pause-parent"] = [f"argocd app set {root} --sync-policy none", pause, *fix, *merge_it, *back]

    acts = [s.line for s in steps if s.only_acts]
    first = [*review, "git merge hotfix"]
    if can_sync:
        first += [land, *acts]
    elif acts:
        opens = next((e for e in gate.edges() if e > merged_at and gate.allows(e)), None)
        if opens is not None:
            minutes = math.ceil((opens + cfg.git_poll_seconds + STEP - merged_at) / 60)
            first += [f"wait {minutes}m  # until the sync window lets the change in", *acts]
    books["git-first"] = first
    return books


# Judgement

def judge(plan_id, lines, sim, steps):
    sim.play(steps)
    track = sim.tracks["fix"]
    relief = next((s["from"] for s in track if s["state"] == "in"), None)
    undone = None
    if relief is not None:
        lost = next((s for s in track if s["from"] > relief and s["state"] != "in"), None)
        if lost:
            back = next((s["from"] for s in track if s["from"] > lost["from"] and s["state"] == "in"), None)
            here = [e for e in sim.events if e["at"] == lost["from"]]
            cause = next((e for e in here if e["tone"] == "bad"), here[-1])
            undone = {"at": lost["from"], "until": back, "by": cause["who"], "text": cause["text"],
                      "latent": lost["state"] == "latent"}
    in_git = sim.git_has_fix() or not sim.fields
    if sim.failed:
        verdict = "refused"
    elif relief is None:
        verdict = "never"
    elif undone:
        verdict = "undone"
    elif not in_git:
        verdict = "unrecorded"
    elif not sim.restored():
        verdict = "left-open"
    else:
        verdict = "holds"
    return {
        "id": plan_id, "title": TITLES[plan_id], "runbook": "\n".join(lines), "verdict": verdict,
        "reliefAt": relief, "undone": undone, "gitAt": sim.git_at, "restored": sim.restored(),
        "appOff": sim.off("app"), "parentOff": sim.off("parent"),
        "tracks": {k: closed(t) for k, t in sim.tracks.items() if t},
        "events": sorted(sim.events, key=lambda e: e["at"]), "failed": sim.failed,
    }


def recommend(bundle, cfg, plans, violations, rewritten, hotfix_problem):
    by = {p["id"]: p for p in plans}
    if violations:
        return None, "Do not ship this. It breaks the boundary policy: " + "; ".join(violations) + "."
    if by["as-is"]["verdict"] == "holds":
        return "as-is", "This command changes nothing that Git declares, so no controller undoes it."
    good = {k: p for k, p in by.items() if p["verdict"] == "holds"}
    stopgap = next((k for k in LEAST_INVASIVE if k in good), None)
    if not good:
        if rewritten:
            return None, f"No order of steps makes this command hold. {rewritten['why']}"
        if hotfix_problem:
            return None, f"This cannot be made to last through Git: {hotfix_problem}."
        return None, "None of these runbooks holds for 24 hours. Open one to see what undoes it."
    if "git-first" in good:
        if not stopgap:
            return "git-first", "Every way to change the cluster first is undone. Only the merge lasts."
        gain = good["git-first"]["reliefAt"] - good[stopgap]["reliefAt"]
        if gain < cfg.gain_minutes * 60:
            return "git-first", (f"A change in the cluster would help only {span(max(gain, 0))} sooner. That is less than "
                                 f"your limit of {cfg.gain_minutes} min, so leave the controllers alone and merge.")
        lead = f"Helps after {span(good[stopgap]['reliefAt'])}; merging first takes {span(good['git-first']['reliefAt'])}. "
    else:
        lead = f"Helps after {span(good[stopgap]['reliefAt'])}. "
    return stopgap, lead + _why(bundle, by, stopgap)


def _why(bundle, by, chosen):
    parts = []
    for k in LEAST_INVASIVE[:LEAST_INVASIVE.index(chosen)]:
        lost = by.get(k, {}).get("undone")
        if k == "fix-then-git" and lost:
            parts.append(f"Without a pause, {lost['by']} undoes it after {span(lost['at'])}.")
        elif k == "pause-app" and lost and bundle.parent:
            parts.append(f"Pausing the app alone fails, because {bundle.parent['metadata']['name']} puts auto-sync back.")
    if chosen == "fix-then-git":
        parts.append("Nothing undoes it before the merge arrives, so no controller has to be paused.")
    elif chosen == "hold-app":
        parts.append("The hold stops this one app and its parent does not see it as drift. "
                     "skip-reconcile is an alpha feature of Argo CD.")
    elif chosen == "pause-parent":
        apps = f"its {bundle.children} apps" if bundle.children else "all its apps"
        parts.append(f"Price: while {bundle.parent['metadata']['name']} is paused, "
                     f"changes to the definitions of {apps} wait.")
    return " ".join(parts)


# What the reader should know beyond the plan

def findings(bundle, fields, after_fix, gate):
    out = []

    def add(tone, text):
        out.append({"tone": tone, "text": text})

    name = bundle.app["metadata"]["name"]
    if bundle.parent:
        root = bundle.parent["metadata"]["name"]
        if bundle.parent_assumed:
            add("warn", f"{name} is managed by {root}, which was not pasted. It is assumed to heal. Paste it to be sure.")
        else:
            add("info", f"{name} is itself managed by {root} (read from its tracking-id).")
    if bundle.head_moved:
        add("warn", "Git is already past the last synced commit. Argo CD syncs the next drift at once, even without self-heal.")
    if not gate.allows(0):
        opens = next((e for e in gate.edges() if gate.allows(e)), None)
        until = f"for {span(opens)}" if opens is not None else "for the whole day"
        add("warn", f"A sync window blocks automated sync {until}. It keeps Argo CD from undoing the fix, "
                    "and keeps the merge out as well.")
    rules = merge.IgnoreRules(bundle.app["spec"])
    if rules.not_read:
        add("warn", f"These ignoreDifferences rules are not evaluated: {', '.join(rules.not_read)}.")
    if "ServerSideApply=true" in options(bundle.app):
        add("warn", "ServerSideApply is on. The result here comes from the client-side merge rules.")
    after = {k: after_fix.get(k) for k in {k for k, _ in fields}}
    for key, obj in after.items():
        git, orig = bundle.git.get(key), bundle.original.get(key)
        if obj is None:
            continue
        if git is None:
            add("warn", f"{key[1]} {key[2]} is not in the Git manifests of {name}, so Argo CD does not watch it.")
        elif autoscaler_of(bundle.live, key):
            continue
        elif not merge.out_of_sync(orig, git, obj, rules):
            if merge.out_of_sync(orig, git, obj):
                add("warn", f"ignoreDifferences hides this change on {key[2]}, but the next full sync still overwrites it "
                            "unless RespectIgnoreDifferences=true is set.")
            else:
                add("warn", f"Argo CD will keep reporting {key[2]} as Synced. It does not see what the fix adds, "
                            "and a rebuilt cluster would come up without it.")
    for key in bundle.git:
        hpa = autoscaler_of(bundle.live, key) if key[1] in WORKLOADS else None
        if hpa and "replicas" in (bundle.git[key].get("spec") or {}):
            add("bad", f"Git and HorizontalPodAutoscaler {hpa[2]} both set the replicas of {key[2]}. "
                       "Every sync resets the count. Remove replicas from Git.")
    return out


def record(bundle, cfg, plan, fields, before, diff, reason, violations):
    """Text for the emergency change ticket."""
    clock = cfg.start.strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"# Emergency change: {bundle.app['metadata']['name']}", "", f"Planned start: {clock}",
             "Requested by: ____  Approved by: ____", "", "## What changes", ""]
    for (key, path), want in fields.items():
        was = before.get((key, path))
        lines.append(f"- {key[1]} {key[2]}: {merge.show_path(path) or 'object'} from `{was}` to `{want}`")
    if reason:
        lines += ["", "## Why this way", "", reason]
    lines += ["", "## Steps", "", "```", plan["runbook"], "```", "", "## Deviation from the baseline", ""]
    if plan["gitAt"] is not None and plan["reliefAt"] is not None and plan["gitAt"] > plan["reliefAt"]:
        lines.append(f"- The cluster differs from Git for {span(plan['gitAt'] - plan['reliefAt'])}.")
    elif plan["gitAt"] is None and fields:
        lines.append("- The change is never recorded in Git.")
    else:
        lines.append("- None: Git changes before the cluster does.")
    for key, who in (("appOff", bundle.app), ("parentOff", bundle.parent)):
        if plan[key]:
            lines.append(f"- Automated sync of {who['metadata']['name']} is off for {span(plan[key])}.")
    if plan["undone"]:
        lines.append(f"- Predicted: {plan['undone']['by']} undoes the change after {span(plan['undone']['at'])}.")
    lines.append(f"- Boundary policy: {'; '.join(violations) if violations else 'no violation introduced'}.")
    if diff:
        lines += ["", "## Change to Git", "", "```diff", diff, "```"]
    name = bundle.app["metadata"]["name"]
    lines += ["", "## Check afterwards", "", f"- `argocd app get {name}` reports Synced and Healthy",
              f"- `argocd app diff {name}` prints nothing"]
    return "\n".join(lines) + "\n"
