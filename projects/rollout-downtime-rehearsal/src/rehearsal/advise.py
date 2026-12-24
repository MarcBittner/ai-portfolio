"""Turn a rehearsal into a decision: ship, wait for a quieter hour, or fix the manifest first.

A finding is only raised with the arithmetic behind it, and a fix is only credited with the
failed requests that a second rehearsal shows it saves.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from .facts import Facts, Release
from .manifests import Bundle, BundleError, deployment_index, documents, parse, replicas_after_sync
from .simulate import Result, live_replicas, rehearse
from .yamledit import apply_edits

CONTAINER = ["spec", "template", "spec", "containers", 0]
HEALTHY = Release()


@dataclass
class Finding:
    id: str
    title: str
    evidence: str
    fix: str | None = None
    edits: list = field(default_factory=list)
    # "this": the change alters the deploy being rehearsed. "next": it only protects later deploys.
    helps: str = "this"
    blocker: bool = False
    saves: int = 0
    saves_next: int = 0


def _up_to_5(seconds: float) -> int:
    return max(5, math.ceil(seconds / 5) * 5)


def _pods(count: int) -> str:
    return "1 pod" if count == 1 else f"{count} pods"


class Case:
    """One change, rehearsed under one set of facts."""

    def __init__(self, before_text: str, after_text: str, facts: Facts, release: Release):
        self.before_text, self.after_text = before_text, after_text
        self.before, self.after = parse(before_text), parse(after_text)
        if self.before.name != self.after.name:
            raise BundleError(f"The two texts are about different Deployments: {self.before.name}, {self.after.name}.")
        self.facts, self.release = facts, release
        docs = documents(after_text)
        self.deployment = deployment_index(docs)
        self.docs = docs
        self.runs: dict[float, Result] = {}

    def at(self, rps: float) -> Result:
        if rps not in self.runs:
            self.runs[rps] = rehearse(self.before, self.after, self.facts, rps, self.release)
        return self.runs[rps]

    def with_edits(self, edits: list) -> "Case":
        return Case(self.before_text, apply_edits(self.after_text, edits), self.facts, self.release)

    def next_deploy(self) -> "Case":
        return Case(self.after_text, self.after_text, self.facts, HEALTHY)

    def container(self) -> dict:
        return self.docs[self.deployment]["spec"]["template"]["spec"]["containers"][0]

    def handler(self, *keys: str) -> dict | None:
        """What the first of these probes asks: a fix must not invent an address the app may not have."""
        for key in keys:
            probe = self.container().get(key) or {}
            for kind in ("httpGet", "tcpSocket", "exec", "grpc"):
                if probe.get(kind):
                    return {kind: probe[kind]}
        return None

    def port(self) -> int | str:
        container = self.container()
        for key in ("livenessProbe", "startupProbe", "readinessProbe"):
            for kind in ("httpGet", "tcpSocket"):
                port = ((container.get(key) or {}).get(kind) or {}).get("port")
                if port:
                    return port
        ports = container.get("ports") or []
        return ports[0].get("containerPort", 8080) if ports and isinstance(ports[0], dict) else 8080


def acceptable(result: Result, facts: Facts, release: Release) -> bool:
    if "database" in result.restarts or result.failed > facts.accept_failed or not result.completed:
        return False
    return (result.rolled_back_at is None) == (release.outcome == "healthy")


def _replicas(case: Case, rps: float) -> Finding | None:
    after, before = case.after, case.before
    live = live_replicas(before, case.facts, rps)
    new = replicas_after_sync(before, after, live)
    if after.autoscaler is None and after.replicas is None and new < live:
        return Finding(
            "replicas",
            "Deleting replicas does not mean leaving them alone",
            f"The field falls back to its default, 1. {_pods(live - new)} of {live} stop in the first second.",
            f"Put replicas: {live} back",
            [(case.deployment, ["spec", "replicas"], live)],
        )
    if after.autoscaler is None or after.keeps_live_replicas:
        return None
    if after.replicas is None and new == live:
        return None
    if after.replicas is None:
        why = "Deleting replicas from Git resets the field to its default, 1."
    else:
        why = f"Git says replicas: {after.replicas}, and the sync writes that over the autoscaler's number."
    if new < live:
        evidence = f"{why} At this hour the autoscaler runs {live}, so {_pods(live - new)} stop in the first second."
    else:
        evidence = f"{why} At this hour that is harmless ({live} running). At a busier hour it is not."
    index = next((i for i, d in enumerate(case.docs) if d and d.get("kind") == "Application"), None)
    if index is None:
        return Finding(
            "replicas",
            "The sync overwrites the autoscaler",
            evidence + " Without the Argo CD Application here, the fix can only be a stopgap.",
            f"Set replicas to {live} for this sync",
            [(case.deployment, ["spec", "replicas"], live)],
        )
    edits = []
    rule = {"group": "apps", "kind": "Deployment", "jsonPointers": ["/spec/replicas"]}
    options = ((case.docs[index].get("spec") or {}).get("syncPolicy") or {}).get("syncOptions") or []
    rules = (case.docs[index].get("spec") or {}).get("ignoreDifferences") or []
    if not any("/spec/replicas" in (r.get("jsonPointers") or []) and r.get("kind") == "Deployment" for r in rules):
        edits.append((index, ["spec", "ignoreDifferences", "-"], rule))
    if "RespectIgnoreDifferences=true" not in options:
        edits.append((index, ["spec", "syncPolicy", "syncOptions", "-"], "RespectIgnoreDifferences=true"))
    return Finding(
        "replicas",
        "The sync overwrites the autoscaler",
        evidence,
        "Tell Argo CD to leave replicas to the autoscaler (apply the Application first)",
        edits,
    )


def _readiness(case: Case, rps: float) -> Finding | None:
    facts, probe = case.facts, case.after.readiness
    needed = facts.boot_s + facts.warm_s
    if probe is None:
        evidence = (
            f"There is no readinessProbe, so a pod counts as ready when its container starts. "
            f"It listens {facts.boot_s} s later"
        )
        evidence += f" and is warm {facts.warm_s} s after that." if facts.warm_s else "."
    elif facts.warm_s == 0 or (facts.warm_path and probe.path == facts.warm_path) or probe.initial_delay >= needed:
        return None
    else:
        what = probe.path or "a check without a path"
        evidence = (
            f"The probe asks {what}, which passes when the port opens. The pod then has {facts.cold_percent:.0f}% of "
            f"its capacity and needs {facts.warm_s} s to warm up, but the old pods already leave."
        )
    base = CONTAINER + ["readinessProbe"]
    if facts.warm_path:
        asks = {"httpGet": {"path": facts.warm_path, "port": case.port()}}
        label = f"Probe {facts.warm_path}, which waits for the warm-up"
    else:
        asks = case.handler("livenessProbe", "startupProbe")
        label = "Add a readinessProbe" if not facts.warm_s else "Hold traffic until the pod is warm"
        if probe is None and asks is None:
            asks = {"httpGet": {"path": "/healthz", "port": case.port()}}
            label += f" with a readinessProbe on /healthz, port {case.port()}" if facts.warm_s else (
                f" on /healthz, port {case.port()}"
            )
            label += " (check that the app has it)"
    whole = {**(asks or {}), "periodSeconds": 5, "failureThreshold": 3}
    if not facts.warm_path and facts.warm_s:
        whole["initialDelaySeconds"] = _up_to_5(needed)
    if probe is None:
        edits = [(case.deployment, base, whole)]
    elif not facts.warm_path:
        edits = [(case.deployment, base + ["initialDelaySeconds"], _up_to_5(needed))]
    elif probe.path:
        edits = [(case.deployment, base + ["httpGet", "path"], facts.warm_path)]
    else:
        edits = [(case.deployment, base, whole)]
    title = "Traffic reaches pods that are not listening yet" if probe is None else "Ready is not the same as warm"
    return Finding("readiness", title, evidence, label, edits)


def _startup(case: Case, rps: float) -> Finding | None:
    restarts, facts, after = case.at(rps).restarts, case.facts, case.after
    if not {"liveness", "startup"} & restarts.keys():
        return None
    if "startup" in restarts:
        probe, name = after.startup, "startup"
    else:
        probe, name = after.liveness, "liveness"
    waits_for_warm = facts.warm_path and probe.path == facts.warm_path
    needed = facts.boot_s + (facts.warm_s if waits_for_warm else 0)
    what = "The boot and warm-up take" if waits_for_warm else "The boot takes"
    first = math.ceil(probe.initial_delay / probe.period) * probe.period
    kill = first + (probe.failures - 1) * probe.period
    evidence = (
        f"Checks start {first} s after the container and {probe.failures} misses, one every {probe.period} s, "
        f"kill it at {kill} s. {what} {needed} s, so no new pod ever comes up."
    )
    misses = math.ceil(max(needed * 2, 30) / 5)
    asks = case.handler(f"{name}Probe") or {"httpGet": {"path": probe.path or "/", "port": case.port()}}
    startup = {**asks, "periodSeconds": 5, "failureThreshold": misses}
    return Finding(
        "startup",
        f"The {name} probe kills pods that are still booting",
        evidence,
        f"Add a startupProbe that allows {misses * 5} s, so liveness starts after the boot"
        if name == "liveness"
        else f"Allow {misses * 5} s in the startupProbe",
        [(case.deployment, CONTAINER + ["startupProbe"], startup)],
        blocker=True,
    )


def _surge_that_fits(case: Case, rps: float) -> int | str | None:
    """The default surge, or else the largest one without a refused connection, at this hour and at the busiest one."""
    hours = {rps, max(case.facts.traffic)}
    top = math.ceil(max(live_replicas(case.before, case.facts, r) for r in hours) / 4)
    for surge in ["25%", *range(top - 1, 0, -1)]:
        trial = case.with_edits(_strategy_edits(case, surge))
        if all("database" not in trial.at(r).restarts for r in hours):
            return surge
    return None


def _strategy_edits(case: Case, surge: int | str) -> list:
    base = ["spec", "strategy"]
    edits = [
        (case.deployment, base + ["rollingUpdate", "maxSurge"], surge),
        (case.deployment, base + ["rollingUpdate", "maxUnavailable"], 0),
    ]
    if case.after.strategy == "Recreate":
        edits.insert(0, (case.deployment, base, {"type": "RollingUpdate"}))
    return edits


def _strategy(case: Case, rps: float) -> Finding | None:
    after, facts, result = case.after, case.facts, case.at(rps)
    refused = "database" in result.restarts
    if not refused and result.unavailable == 0 and after.strategy == "RollingUpdate":
        return None
    surge = _surge_that_fits(case, rps)
    count = result.replicas_after_sync
    if refused:
        evidence = (
            f"Up to {_pods((result.peak_connections_wanted - facts.db_other) // facts.db_pool)} ask for "
            f"{facts.db_pool} connections each, plus {facts.db_other} from others: {result.peak_connections_wanted} "
            f"of {facts.db_max}. PostgreSQL refuses the rest, also for every other client of this database."
        )
        if after.surge not in (0, 1):
            evidence += " Pods that are shutting down still hold theirs and maxSurge does not count them."
        fix = f"Set maxSurge {surge} and maxUnavailable 0" if surge else None
        if surge is None:
            evidence += " Even one extra pod does not fit: lower the pool size or raise max_connections."
        edits = _strategy_edits(case, surge) if surge else []
        return Finding("database", "The surge runs PostgreSQL out of connections", evidence, fix, edits, blocker=True)
    if after.strategy == "Recreate":
        evidence = f"Recreate stops all {_pods(count)} before it starts a new one."
    else:
        evidence = (
            f"maxUnavailable {after.unavailable} of {count} lets {_pods(result.unavailable)} stop before a new one is "
            f"ready. The deploy goes down to {result.least_capacity:,.0f} requests/s of capacity, with {rps:,.0f} arriving."
        )
    if surge is None:
        return Finding("strategy", "The rollout gives away capacity", evidence + " No surge fits the database.")
    edits = _strategy_edits(case, surge)
    label = f"Set maxSurge {surge} and maxUnavailable 0: add first, then remove"
    return Finding("strategy", "The rollout gives away capacity", evidence, label, edits)


def _shutdown_needs(facts: Facts) -> tuple[int, int]:
    hook = facts.propagation_s + (5 if facts.propagation_s else 0)
    if facts.on_sigterm == "exit" and facts.slow_percent:
        hook = facts.propagation_s + facts.slow_s
    return hook, hook + (facts.slow_s if facts.slow_percent else 0) + 5


def _replaces(case: Case) -> str:
    hook = (case.container().get("lifecycle") or {}).get("preStop") or {}
    return ", which replaces the preStop hook you have" if hook and "sleep" not in hook else ""


def _pre_stop(case: Case, rps: float) -> list[Finding]:
    facts, found = case.facts, []
    lag = facts.propagation_s
    hook, grace = _shutdown_needs(facts)
    old, new = case.before, case.after
    lost = case.at(rps).lost.get("shutdown", 0)
    if old.pre_stop < lag and lost:
        found.append(
            Finding(
                "old-shutdown",
                "The pods this deploy stops still run the old template",
                f"They stop listening {old.pre_stop} s after they are told to go and still get traffic until {lag} s. "
                f"That loses {lost:,} requests here. Nothing in this change can reach pods that already run, "
                "so the only lever is the hour.",
            )
        )
    if new.pre_stop < lag:
        edits = [(case.deployment, CONTAINER + ["lifecycle", "preStop"], {"sleep": {"seconds": hook}})]
        if new.grace < grace:
            edits.append((case.deployment, ["spec", "template", "spec", "terminationGracePeriodSeconds"], grace))
        found.append(
            Finding(
                "shutdown",
                "Pods stop listening before traffic stops coming",
                f"SIGTERM and the endpoint update leave at the same time. The update takes {lag} s to arrive, "
                f"preStop waits {new.pre_stop} s.",
                f"Add a {hook} s preStop sleep{_replaces(case)} (native sleep needs Kubernetes 1.30)",
                edits,
                helps="next",
            )
        )
    return found


def _grace(case: Case, rps: float) -> list[Finding]:
    facts, found = case.facts, []
    if not facts.slow_percent:
        return found
    hook, grace = _shutdown_needs(facts)

    def cut_after(bundle: Bundle) -> int:
        """Seconds the longest request may still run once the pod is told to stop."""
        return bundle.pre_stop if facts.on_sigterm == "exit" else bundle.grace

    needed = facts.slow_s + facts.propagation_s
    lost = case.at(rps).lost.get("cut", 0)
    old, new = case.before, case.after
    if lost and cut_after(old) < needed:
        found.append(
            Finding(
                "old-grace",
                "The pods this deploy stops cut long requests off",
                f"They get {cut_after(old)} s, set by the template they started with. The longest request takes "
                f"{facts.slow_s} s and can arrive up to {facts.propagation_s} s late. {lost:,} are cut here.",
            )
        )
    if cut_after(new) < needed:
        edits = [(case.deployment, ["spec", "template", "spec", "terminationGracePeriodSeconds"], max(grace, new.grace))]
        label = f"Set terminationGracePeriodSeconds to {max(grace, new.grace)}"
        evidence = (
            f"terminationGracePeriodSeconds {new.grace} is shorter than the {facts.slow_s} s request plus "
            f"{facts.propagation_s} s of late arrivals."
        )
        if facts.on_sigterm == "exit":
            edits.insert(0, (case.deployment, CONTAINER + ["lifecycle", "preStop"], {"sleep": {"seconds": hook}}))
            label = f"Sleep {hook} s in preStop{_replaces(case)}, because the app does not finish its requests on SIGTERM"
            evidence = f"The app exits on SIGTERM without finishing its requests, {new.pre_stop} s after the stop."
        found.append(Finding("grace", "Long requests are killed half way", evidence, label, edits, helps="next"))
    return found


def _guard(case: Case, rps: float) -> list[Finding]:
    release, facts, after, result = case.release, case.facts, case.after, case.at(rps)
    found = []
    one_pod = facts.pull_s + facts.boot_s + facts.warm_s
    if not release.rollback:
        return [
            Finding(
                "no-rollback",
                "Nothing takes the bad version back",
                "Kubernetes only marks the rollout as failed after progressDeadlineSeconds. Undoing it is up to the "
                "pipeline: switch automatic rollback on below.",
            )
        ]
    if release.outcome == "errors":
        hold = facts.propagation_s + release.window_s + release.rollback_takes_s + 5
        if after.min_ready < hold:
            edits = []
            if after.deadline < hold + 2 * one_pod:
                edits.append((case.deployment, ["spec", "progressDeadlineSeconds"], hold + 2 * one_pod + 60))
            edits.append((case.deployment, ["spec", "minReadySeconds"], hold))
            found.append(
                Finding(
                    "guard",
                    "The rollout is faster than the alert",
                    f"The error rate needs {release.window_s} s to prove itself. By the rollback the bad version answers "
                    f"{result.peak_new_share:.0%} of all requests, because minReadySeconds is {after.min_ready}.",
                    f"Set minReadySeconds to {hold}, so the first step waits for the verdict (each step gets slower)",
                    edits,
                )
            )
    else:
        deadline = max(60, _up_to_5(3 * (one_pod + after.min_ready)))
        if after.deadline > 2 * deadline:
            found.append(
                Finding(
                    "deadline",
                    "A dead rollout is noticed late",
                    f"A pod needs {one_pod} s to come up, but the rollout only counts as failed after "
                    f"{after.deadline} s without progress. The rollback waits for that.",
                    f"Set progressDeadlineSeconds to {deadline}",
                    [(case.deployment, ["spec", "progressDeadlineSeconds"], deadline)],
                )
            )
    return found


def _capacity(case: Case, rps: float) -> Finding | None:
    result = case.at(rps)
    room = result.live_replicas * case.facts.rps_per_pod
    if rps <= room:
        return None
    return Finding(
        "capacity",
        "Too small before any deploy",
        f"{_pods(result.live_replicas)} serve {room:,.0f} requests/s and {rps:,.0f} arrive. "
        "Add replicas first. No rollout setting helps here.",
        blocker=True,
    )


def findings(case: Case, rps: float) -> list[Finding]:
    single: list[Callable] = [_capacity, _replicas, _startup, _strategy, _readiness]
    found = [f for f in (rule(case, rps) for rule in single) if f]
    found += _pre_stop(case, rps) + _grace(case, rps)
    if case.release.outcome != "healthy":
        found = _guard(case, rps) + found
    failed, failed_next = case.at(rps).failed, None
    for finding in found:
        if not finding.edits:
            continue
        fixed = case.with_edits(finding.edits)
        finding.saves = max(0, failed - fixed.at(rps).failed)
        if finding.helps == "next":
            if failed_next is None:
                failed_next = case.next_deploy().at(rps).failed
            finding.saves_next = max(0, failed_next - fixed.next_deploy().at(rps).failed)
    found.sort(key=lambda f: (not f.blocker, -max(f.saves, f.saves_next), f.fix is None))
    return found


def fix(before_text: str, after_text: str, facts: Facts, release: Release, rps: float, only: str | None = None) -> str:
    """Apply one fix, or all of them. One fix can uncover the next, so all means until none is left."""
    if only:
        case = Case(before_text, after_text, facts, release)
        chosen = next((f for f in findings(case, rps) if f.id == only and f.edits), None)
        if chosen is None:
            raise BundleError("That fix does not apply any more. Rehearse again.")
        return apply_edits(after_text, chosen.edits)
    for _ in range(12):
        case = Case(before_text, after_text, facts, release)
        chosen = next((f for f in findings(case, rps) if f.edits), None)
        if chosen is None:
            break
        after_text = apply_edits(after_text, chosen.edits)
    return after_text


def _clock(hour: int) -> str:
    return f"{hour % 24:02d}:00"


def windows(good: list[bool]) -> list[tuple[int, int]]:
    """Runs of good hours as (first, one past the last), joined across midnight."""
    if all(good):
        return [(0, 24)]
    runs = []
    for start in range(24):
        if good[start] and not good[start - 1]:
            length = 1
            while good[(start + length) % 24]:
                length += 1
            runs.append((start, (start + length) % 24))
    return runs


def verdict(case: Case, hour: int) -> dict:
    facts, release = case.facts, case.release
    result = case.at(facts.traffic[hour])
    good = [acceptable(case.at(rps), facts, release) for rps in facts.traffic]
    runs = windows(good)
    lost = f"{result.failed:,} of {result.requests:,} requests fail"
    said = " and ".join(f"{_clock(a)} to {_clock(b)}" for a, b in runs)
    if not result.completed:
        end = "never finishes" if result.stuck_at is not None else "is not finished after an hour"
        lost += f" and the rollout {end}"
    if "database" in result.restarts:
        lost += " and PostgreSQL turns connections away"
    if release.outcome == "healthy" and result.rolled_back_at is not None:
        lost += f" and the pipeline gives up and rolls back after {result.rolled_back_at} s"
    if release.outcome != "healthy":
        when = f"It is undone after {result.rolled_back_at} s" if result.rolled_back_at else "Nobody undoes it"
        endless = result.rolled_back_at is None and result.failing_at_end >= 1
        if release.rollback and result.rolled_back_at is None:
            when = "The alert does not fire within this rehearsal"
        if endless:
            lost += f", and {result.failing_at_end:,.0f} a second keep failing until someone steps in"
        word = "ship" if good[hour] else "wait"
        title = "A bad version does no harm" if good[hour] else f"A bad version costs {result.failed:,} requests"
        if endless and not good[hour]:
            title = "A bad version keeps failing requests"
        if not good[hour] and not result.failed:
            title = "A bad version leaves the rollout stuck"
        return {"status": word, "title": title, "reason": f"{when}. {lost}.", "good": good}
    if good[hour]:
        limit = f", within the {facts.accept_failed:,} you accept" if result.failed else ""
        return {"status": "ship", "title": f"Ship it at {_clock(hour)}", "reason": f"{lost}{limit}.", "good": good}
    if runs:
        return {
            "status": "wait",
            "title": f"Not at {_clock(hour)}",
            "reason": f"{lost}. You accept {facts.accept_failed:,}. As written, this change only fits from {said} Central.",
            "good": good,
        }
    return {"status": "hold", "title": "Do not merge", "reason": f"{lost}, and no hour of the day is safe.", "good": good}
