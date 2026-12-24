"""Plays a runbook against the controllers that react to it, second by second, for 24 hours.

The controllers are Argo CD (the app and its app-of-apps parent), the horizontal pod autoscaler, and
the pods that read a ConfigMap only when they start. The rules follow autoSync, alreadyAttemptedSync
and CanSync in Argo CD 3.6.
"""

import copy
import heapq
import itertools
from dataclasses import dataclass
from datetime import UTC, datetime

from . import merge
from .commands import WORKLOADS, carry_out
from .errors import InputError
from .windows import Gate, Window

HORIZON = 24 * 3600
STEP = 10
HPA_EVERY = 15
HPA_CALM = 300
HOLD = "argocd.argoproj.io/skip-reconcile"
REFRESH = "argocd.argoproj.io/refresh"
PATHS = "argocd.argoproj.io/manifest-generate-paths"
MAX_FIGHT = 6
NEXT_RELEASE = "example.com/next-release"


@dataclass
class Settings:
    start: datetime = datetime(2026, 11, 12, 3, 12, tzinfo=UTC)
    review_minutes: int = 12
    gain_minutes: int = 10
    next_merge_minutes: int = 358
    next_release_minutes: int = 560
    self_heal_seconds: int = 5
    git_poll_seconds: int = 180
    allow_hold: bool = True


@dataclass
class Revision:
    at: int
    objs: dict
    touches: bool


def policy_of(app):
    """off, auto or held, as the controller reads the live Application."""
    if str((app["metadata"].get("annotations") or {}).get(HOLD, "")).lower() in ("true", "1", "t"):
        return "held"
    auto = (app["spec"].get("syncPolicy") or {}).get("automated")
    return "auto" if auto is not None and auto.get("enabled") is not False else "off"


def automated(app):
    return (app["spec"].get("syncPolicy") or {}).get("automated") or {}


def options(app):
    return set((app["spec"].get("syncPolicy") or {}).get("syncOptions") or [])


def gate_for(app, projects, start):
    project = projects.get(app["spec"].get("project"))
    raw = ((project or {}).get("spec") or {}).get("syncWindows") or []
    if not isinstance(raw, list):
        raise InputError("spec.syncWindows of the AppProject is not a list")
    windows = [w for w in map(Window, raw) if w.matches(app)]
    return Gate(windows, start, HORIZON)


class Controller:
    """Argo CD's view of one Application."""

    def __init__(self, sim, key, revisions, gate, last_synced):
        self.sim, self.key, self.revisions, self.gate = sim, key, revisions, gate
        self.name = key[2]
        self.synced = last_synced
        self.seen = 0
        self.compared = 0
        self.heals = 0
        self.last_op = -10**9
        self.woken = -10**9

    @property
    def app(self):
        return self.sim.live[self.key]

    def known(self, t):
        aged = max(i for i, r in enumerate(self.revisions) if r.at <= t - self.sim.cfg.git_poll_seconds)
        self.seen = max(self.seen, aged)
        return self.seen

    def drift(self, target):
        rules = merge.IgnoreRules(self.app["spec"])
        return [k for k, want in target.items() if k not in self.sim.live
                or merge.out_of_sync(self.sim.original.get(k), want, self.sim.live[k], rules)]

    def orphans(self, target):
        return [k for k in self.revisions[0].objs if k not in target and k in self.sim.live]

    def attempted(self, known):
        if known == self.synced:
            return True
        paths = PATHS in (self.app["metadata"].get("annotations") or {})
        return paths and self.synced >= 0 and not any(r.touches for r in self.revisions[self.synced + 1:known + 1])

    def reconcile(self, t, force=False):
        state = policy_of(self.app)
        if state == "held" or not force and t < self.woken + self.sim.cfg.self_heal_seconds:
            return  # On hold, or it has not noticed the latest change yet; that wake-up is already queued.
        notes = self.app["metadata"].get("annotations") or {}
        if REFRESH in notes:
            force = True
            notes = {k: v for k, v in notes.items() if k != REFRESH}
            self.sim.live[self.key] = self.app | {"metadata": self.app["metadata"] | {"annotations": notes}}
        if force:
            self.seen = len(self.revisions) - 1
        known = self.known(t)
        target = self.revisions[known].objs
        drift, orphans = self.drift(target), self.orphans(target)
        if known != self.compared:
            self.compared = known
            if not drift and not orphans:
                self.sim.say(t, self.name, "sees the new commit: the cluster already matches Git", "good")
        prune = bool(automated(self.app).get("prune"))
        if state != "auto" or not self.gate.allows(t) or not (drift or prune and orphans):
            return
        if not self.attempted(known):
            self.heals = 0
            self.sync(t, known, drift, orphans if prune else [], "a new commit")
            return
        if not automated(self.app).get("selfHeal"):
            return
        wait = min(2 * 3 ** (self.heals - 1), 300) if self.heals else 0
        if t < self.last_op + wait:
            self.sim.at(self.last_op + wait, lambda now: self.reconcile(now))
            return
        self.heals += 1
        self.sync(t, known, drift, orphans if prune else [], "self-heal", only=drift)

    def sync(self, t, known, drift, prune, why, only=None):
        target = self.revisions[known].objs
        opts = options(self.app)
        if only is None:
            only = drift if "ApplyOutOfSyncOnly=true" in opts else list(target)
        rules = merge.IgnoreRules(self.app["spec"])
        live, before = self.sim.live, dict(self.sim.live)
        for k in only:
            want = target[k]
            if k in live and "RespectIgnoreDifferences=true" in opts:
                want = rules.keep_live(want, live[k])
            if k not in live or "Replace=true" in opts:
                live[k] = want
            else:
                live[k] = merge.apply(self.sim.original.get(k), want, live[k])
            self.sim.original[k] = target[k]
        for k in prune:
            live.pop(k, None)
        self.synced = self.compared = known
        self.last_op = t
        self.sim.changed(t, before, self.name, why)


class Sim:
    def __init__(self, bundle, cfg, fields, hotfix):
        self.bundle, self.cfg, self.fields, self.hotfix = bundle, cfg, fields, hotfix
        self.queue, self.order = [], itertools.count()
        self.events, self.failed = [], []
        # Objects are replaced, never changed in place, so runs can share them.
        self.live = dict(bundle.live)
        self.original = dict(bundle.original)
        self.app_key = merge.ref(bundle.app)
        self.live[self.app_key] = copy.deepcopy(bundle.app)
        self.revisions = [Revision(-10**9, bundle.git, True)]
        # With the path annotation, a newer HEAD that caused no sync did not touch this app.
        paths = PATHS in (bundle.app["metadata"].get("annotations") or {})
        synced = -1 if bundle.head_moved and not paths else 0
        self.child = Controller(self, self.app_key, self.revisions,
                                gate_for(bundle.app, bundle.projects, cfg.start), synced)
        self.controllers = [self.child]
        self.parent = None
        if bundle.parent:
            key = merge.ref(bundle.parent)
            self.live[key] = copy.deepcopy(bundle.parent)
            self.original[self.app_key] = copy.deepcopy(bundle.app)
            revs = [Revision(-10**9, {self.app_key: bundle.app}, True)]
            self.parent = Controller(self, key, revs, gate_for(bundle.parent, bundle.projects, cfg.start), 0)
            self.controllers.append(self.parent)
        self.read = {k: self._configs_of(o) for k, o in self.live.items() if k[1] in WORKLOADS}
        self.replicas_fight = 0
        self.tracks = {"fix": [], "app": [], "parent": []}
        self.normal = {"app": policy_of(bundle.app), "parent": policy_of(bundle.parent) if bundle.parent else None}
        self.git_at = None

    # Clock

    def at(self, t, fn):
        if t <= HORIZON:
            heapq.heappush(self.queue, (t, next(self.order), fn))

    def play(self, steps):
        self._sample(0)
        t = 0
        for step in steps:
            if step.op == "wait":
                t += step.args[0]
                continue
            self.at(t, lambda now, s=step: self._do(now, s))
            t += STEP
        self.end_of_runbook = t
        for minutes, touches in ((self.cfg.next_merge_minutes, False), (self.cfg.next_release_minutes, True)):
            if minutes:
                self.at(minutes * 60, lambda now, x=touches: self._others_merge(now, x))
        for c in self.controllers:
            for edge in c.gate.edges():
                self.at(edge, lambda now, c=c: self._window_edge(now, c))
        while self.queue:
            now, _, fn = heapq.heappop(self.queue)
            fn(now)
            self._sample(now)
        return self

    def say(self, t, who, text, tone="info"):
        self.events.append({"at": t, "who": who, "text": text, "tone": tone})

    # What the runbook does

    def _do(self, t, step):
        try:
            if step.op.startswith("app-"):
                self._argocd(t, step)
            elif step.op == "git-merge":
                if not self.hotfix:
                    raise InputError("this fix has no hotfix branch to merge")
                self._commit(t, self.hotfix, True, "you", "the fix is merged to Git")
            elif step.op == "git-revert":
                if not self.bundle.previous:
                    raise InputError("git revert needs the commit before: paste it under Previous Git manifests")
                self._commit(t, self.bundle.previous, True, "you", "the last release is reverted in Git")
            else:
                before = dict(self.live)
                self.say(t, "you", step.line)
                key = carry_out(step, self.live, self.bundle.previous)
                if step.is_restart:
                    self.read[key] = self._configs_of(self.live[key])
                    self.say(t, key[2], "new pods start and read their configuration again", "good")
                self.changed(t, before, "you", None)
        except InputError as e:
            self.failed.append({"line": step.line, "reason": str(e)})
            self.say(t, "you", f"{step.line}: refused, {e}", "bad")

    def _controller(self, name):
        hit = next((c for c in self.controllers if c.name == name.split("/")[-1]), None)
        if not hit:
            raise InputError(f"Application {name} is not in the pasted Argo CD objects")
        return hit

    def _argocd(self, t, step):
        c = self._controller(step.args[0])
        verb = step.op[4:]
        if verb == "set":
            self.say(t, "you", step.line)
            before = dict(self.live)
            self.live[c.key] = self._set_policy(step, copy.deepcopy(c.app))
            self.changed(t, before, "you", None)
        elif verb == "get":
            if "refresh" not in step.flags and "hard-refresh" not in step.flags:
                raise InputError("argocd app get changes nothing: add --refresh")
            if policy_of(c.app) == "held":
                raise InputError("the app is on hold and will not refresh")
            self.say(t, "you", step.line)
            c.reconcile(t, force=True)
        else:
            if not c.gate.allows(t, manual=True):
                raise InputError("cannot sync: blocked by sync window")
            if policy_of(c.app) == "held":
                raise InputError("the app is on hold, so the sync would never start")
            if verb == "sync":
                self.say(t, "you", step.line)
                c.seen = len(c.revisions) - 1
                target = c.revisions[c.seen].objs
                c.heals = 0
                c.sync(t, c.seen, c.drift(target), c.orphans(target) if "prune" in step.flags else [], "your sync")
                return
            if policy_of(c.app) == "auto":
                raise InputError("rollback cannot be initiated when auto-sync is enabled")
            if c is not self.child or not self.bundle.previous:
                raise InputError("rollback needs the earlier version: paste it under Previous Git manifests")
            self.say(t, "you", step.line)
            before = dict(self.live)
            for k, want in self.bundle.previous.items():
                self.live[k] = merge.apply(self.original.get(k), want, self.live.get(k, {}))
                self.original[k] = want
            c.synced, c.last_op = -1, t
            self.changed(t, before, "you", None)

    def _set_policy(self, step, app):
        policy = dict(app["spec"].get("syncPolicy") or {})
        want = (step.flags.get("sync-policy") or [None])[0]
        if want in ("none", "manual"):
            policy.pop("automated", None)
        elif want in ("automated", "automatic", "auto"):
            policy["automated"] = {}
        elif want or not {"self-heal", "auto-prune", "allow-empty"} & set(step.flags):
            raise InputError("argocd app set is replayed for --sync-policy, --self-heal and --auto-prune only")
        for flag, name in (("self-heal", "selfHeal"), ("auto-prune", "prune"), ("allow-empty", "allowEmpty")):
            if flag in step.flags:
                auto = policy.setdefault("automated", {"enabled": False})
                auto[name] = step.flags[flag][0] == "true"
        app["spec"]["syncPolicy"] = policy
        if not policy:
            del app["spec"]["syncPolicy"]
        return app

    # What Git does

    def _commit(self, t, objs, touches, who, text):
        self.revisions.append(Revision(t, objs, touches))
        self.say(t, who, text)
        if self.git_at is None and self.git_has_fix():
            self.git_at = t
        poll = t + self.cfg.git_poll_seconds
        self.at(poll, lambda now: self.child.reconcile(now))
        if self.parent and self._repo(self.parent) == self._repo(self.child):
            self.parent.revisions.append(Revision(t, self.parent.revisions[-1].objs, False))
            self.at(poll, lambda now: self.parent.reconcile(now))

    @staticmethod
    def _repo(c):
        return (c.app["spec"].get("source") or {}).get("repoURL")

    def _others_merge(self, t, touches):
        objs = dict(self.revisions[-1].objs)
        if touches and objs:
            key = next((k for k in objs if k[1] in WORKLOADS), next(iter(objs)))
            first = objs[key] = copy.deepcopy(objs[key])
            # A release changes the pod template, so its pods start again.
            meta = first["spec"]["template"].setdefault("metadata", {}) if ref_is_workload(first) else first["metadata"]
            meta["annotations"] = dict(meta.get("annotations") or {}) | {NEXT_RELEASE: "true"}
        text = "the next release of this app is merged" if touches else "somebody merges another change to the same repo"
        self._commit(t, objs, touches, "Git", text)

    def _window_edge(self, t, c):
        opens = c.gate.allows(t)
        self.say(t, "sync window", f"automated sync of {c.name} is {'allowed again' if opens else 'blocked from now'}")
        if opens:
            self.at(t + self.cfg.git_poll_seconds, lambda now: c.reconcile(now))

    # What reacts to a change

    def changed(self, t, before, who, why):
        """Log what moved, then wake every controller that watches it."""
        moved = [k for k in {**before, **self.live} if before.get(k) != self.live.get(k)]
        for k in moved:
            old, new = before.get(k), self.live.get(k)
            if k[1] in WORKLOADS and new and (old or {}).get("spec", {}).get("template") != new["spec"].get("template"):
                self.read[k] = self._configs_of(new)
            if who != "you":
                self.say(t, who, f"{why}: {self._describe(k, old, new)}", self._tone(k, old, new))
        if who != "you" and not moved:
            self.say(t, who, f"{why}: nothing to change, the cluster already matches Git", "good")
        if any(k != c.key for k in moved for c in self.controllers):
            self._wake_autoscalers(t)
        soon = t + self.cfg.self_heal_seconds
        for c in self.controllers:
            owned = any(k in c.revisions[-1].objs or k in c.revisions[0].objs for k in moved)
            if owned or c.key in moved:
                c.woken = t
                self.at(soon, lambda now, c=c: c.reconcile(now))
            if c.key in moved:
                self.at(t + self.cfg.git_poll_seconds, lambda now, c=c: c.reconcile(now))

    def _tone(self, key, old, new):
        was, now = self._field_state(key, old), self._field_state(key, new)
        return "info" if was == now else "good" if now else "bad"

    def _field_state(self, key, obj):
        leaves = leaves_of(obj)
        return all(merge.same(leaves.get(p), v, p) for (k, p), v in self.fields.items() if k == key)

    @staticmethod
    def _describe(key, old, new):
        if old is None or new is None:
            return f"{key[1]} {key[2]} {'created' if new else 'deleted'}"
        if key[1] == "Application" and policy_of(old) != "auto" and policy_of(new) == "auto":
            return f"auto-sync of {key[2]} is on again"
        parts = []
        for p, (a, b) in list(merge.changed(old, new).items())[:3]:
            parts.append("the new release is rolled out" if p[-1] == NEXT_RELEASE else f"{short_path(p)} {show(a)} to {show(b)}")
        return f"{key[1]} {key[2]}, " + "; ".join(parts or ["order of a list"])

    def _wake_autoscalers(self, t):
        for k in self.live:
            if k[1] == "HorizontalPodAutoscaler":
                want, target, _ = self._autoscaler_wants(k)
                now = self.live[target]["spec"].get("replicas", 1) if target else None
                if target and now != want:
                    low, high = hpa_range(self.live[k])
                    slow = low <= now <= high and want < now
                    self.at(t + (HPA_CALM if slow else HPA_EVERY), lambda at, k=k: self._autoscale(at, k))

    def _autoscaler_wants(self, key):
        spec = self.live[key].get("spec") or {}
        to = spec.get("scaleTargetRef") or {}
        target = next((k for k in self.live if k[1] == to.get("kind") and k[2] == to.get("name")), None)
        if not target or self.live[target]["spec"].get("replicas") == 0:
            return None, None, None
        low, high = hpa_range(self.live[key])
        start = self.bundle.live.get(target, {}).get("spec", {}).get("replicas", low)
        want = self.bundle.hpa_desired.get(key, start)
        return min(max(want, low), high), target, (low, high)

    def _autoscale(self, t, key):
        if key not in self.live or self.replicas_fight >= MAX_FIGHT:
            return
        want, target, _ = self._autoscaler_wants(key)
        if not target or self.live[target]["spec"].get("replicas", 1) == want:
            return
        self.replicas_fight += 1
        before = dict(self.live)
        obj = self.live[target] = copy.deepcopy(self.live[target])
        obj["spec"]["replicas"] = want
        self.changed(t, before, "autoscaler", f"HorizontalPodAutoscaler {key[2]}")

    # What the pods see

    def _configs_of(self, workload):
        names = start_time_configs(workload)
        return {k: copy.deepcopy(self.live[k].get("data") or {}) for k in self.live
                if k[1] == "ConfigMap" and k[2] in names}

    def _pods_have(self, key, path, value):
        """A ConfigMap value counts once the pods that read it at start have started since."""
        if key[1] != "ConfigMap" or path[:1] != ("data",) or len(path) != 2:
            return True
        copies = [r[key] for w, r in self.read.items() if key in r and w in self.live]
        return all(c.get(path[1]) == value for c in copies)

    def _sample(self, t):
        in_cluster = all(self._field_state(k, self.live.get(k)) for k in {k for k, _ in self.fields})
        in_pods = all(self._pods_have(k, p, v) for (k, p), v in self.fields.items())
        config = any(k[1] == "ConfigMap" for k, _ in self.fields)
        fix = "in" if in_cluster and in_pods else "unread" if in_cluster else "latent" if in_pods and config else "out"
        states = {"fix": fix, "app": policy_of(self.live[self.app_key])}
        if self.parent:
            states["parent"] = policy_of(self.live[self.parent.key])
        for name, state in states.items():
            track = self.tracks[name]
            if track and track[-1]["from"] == t:
                track.pop()
            if not track or track[-1]["state"] != state:
                track.append({"from": t, "state": state})

    def off(self, who):
        """Seconds without the automated sync this Application normally has."""
        if self.normal[who] != "auto":
            return 0
        return sum(s["to"] - s["from"] for s in closed(self.tracks[who]) if s["state"] != "auto")

    def restored(self):
        return all(t[-1]["state"] == self.normal[who] for who in ("app", "parent") if (t := self.tracks[who]))

    def git_has_fix(self):
        head = self.revisions[-1].objs
        by_key = {k for k, _ in self.fields}
        deleted = {k for k, p in self.fields if p == ()}
        return bool(by_key) and all((k in head) != (k in deleted) and self._field_state(k, head.get(k)) for k in by_key)


def closed(track):
    """A track with the end of every stretch filled in."""
    ends = [s["from"] for s in track[1:]] + [HORIZON]
    return [s | {"to": e} for s, e in zip(track, ends, strict=True)]


def ref_is_workload(obj):
    return obj.get("kind") in WORKLOADS and isinstance((obj.get("spec") or {}).get("template"), dict)


def leaves_of(obj):
    return {(): "present"} | merge.flatten(obj) if obj else {}


def hpa_range(hpa):
    spec = hpa.get("spec") or {}
    try:
        low, high = int(spec.get("minReplicas") or 1), int(spec.get("maxReplicas") or 1)
    except (TypeError, ValueError):
        raise InputError("minReplicas and maxReplicas of the autoscaler must be numbers") from None
    return min(low, high), high


def start_time_configs(workload):
    """ConfigMaps a pod reads only when it starts: as variables, or mounted with subPath."""
    pod = ((workload.get("spec") or {}).get("template") or {}).get("spec") or {}
    names, by_volume = set(), {}
    for v in pod.get("volumes") or []:
        if isinstance(v.get("configMap"), dict):
            by_volume[v.get("name")] = v["configMap"].get("name")
    for c in (pod.get("containers") or []) + (pod.get("initContainers") or []):
        names |= {(e.get("configMapRef") or {}).get("name") for e in c.get("envFrom") or []}
        names |= {((e.get("valueFrom") or {}).get("configMapKeyRef") or {}).get("name") for e in c.get("env") or []}
        names |= {by_volume.get(m.get("name")) for m in c.get("volumeMounts") or [] if m.get("subPath")}
    return names - {None}


def short_path(path):
    text = merge.show_path(path)
    for prefix in ("spec.template.spec.containers", "spec.template.spec.", "spec."):
        if text.startswith(prefix):
            return text[len(prefix):]
    return text


def show(value):
    text = "(none)" if value is None else str(value)
    if "@sha256:" in text:
        head, digest = text.split("@sha256:", 1)
        text = f"{head.rsplit('/', 1)[-1]}@{digest[:8]}"
    return text if len(text) <= 80 else text[:77] + "..."
