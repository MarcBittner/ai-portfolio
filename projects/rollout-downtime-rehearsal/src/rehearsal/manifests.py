"""Read a bundle of Kubernetes and Argo CD documents and pull out what decides a rollout."""

import re
from dataclasses import dataclass, field

import yaml

MAX_PODS = 60
MAX_DEPTH = 40
Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class BundleError(ValueError):
    """The text is not something a rollout can be rehearsed from. The message is for the reader."""


@dataclass(frozen=True)
class Probe:
    path: str | None
    initial_delay: int = 0
    period: int = 10
    failures: int = 3
    successes: int = 1


@dataclass(frozen=True)
class Autoscaler:
    minimum: int
    maximum: int
    target: float


@dataclass(frozen=True)
class Bundle:
    name: str
    image: str
    replicas: int | None
    strategy: str
    surge: int | str
    unavailable: int | str
    min_ready: int
    deadline: int
    readiness: Probe | None
    liveness: Probe | None
    startup: Probe | None
    pre_stop: int
    grace: int
    autoscaler: Autoscaler | None
    has_application: bool
    keeps_live_replicas: bool
    server_side_apply: bool
    has_pdb: bool
    notes: list[str] = field(default_factory=list)


def documents(text: str) -> list[dict | None]:
    """Every YAML document in order. The positions matter: edits address a document by its index."""
    try:
        depth = 0
        for event in yaml.parse(text, Loader=Loader):
            depth += isinstance(event, yaml.CollectionStartEvent) - isinstance(event, yaml.CollectionEndEvent)
            if depth > MAX_DEPTH:
                raise BundleError("This YAML is nested too deeply.")
            if isinstance(event, yaml.AliasEvent):
                raise BundleError("YAML aliases (*name) are not supported. Write the value out.")
        docs = list(yaml.load_all(text, Loader=Loader))
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        where = f" on line {mark.line + 1}" if mark else ""
        raise BundleError(f"This is not valid YAML{where}: {getattr(error, 'problem', None) or 'cannot read it'}.") from (
            error
        )
    except (RecursionError, ValueError, TypeError) as error:
        if isinstance(error, BundleError):
            raise
        raise BundleError("This YAML cannot be read.") from error
    for doc in docs:
        if doc is not None and not isinstance(doc, dict):
            raise BundleError("Every YAML document must be a Kubernetes object with a kind.")
    return docs


def _dict(value, where: str) -> dict:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise BundleError(f"{where} must be a mapping.")
    return value


def _list(value, where: str) -> list:
    if value is None:
        return []
    if not isinstance(value, list):
        raise BundleError(f"{where} must be a list.")
    return value


def _whole(source: dict, key: str, default: int | None, where: str, low: int = 0, high: int = 100_000):
    value = source.get(key)
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise BundleError(f"{where}.{key} must be a whole number from {low} to {high}.")
    return value


def _count_or_percent(source: dict, key: str) -> int | str:
    value = source.get(key, "25%")
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_PODS:
        return value
    if isinstance(value, str) and re.fullmatch(r"\d{1,3}%", value) and (key == "maxSurge" or int(value[:-1]) <= 100):
        return value
    raise BundleError(f'rollingUpdate.{key} must be a number of pods or a percentage such as "25%".')


def _probe(container: dict, key: str) -> Probe | None:
    raw = container.get(key)
    if raw is None:
        return None
    raw = _dict(raw, key)
    path = None
    if "httpGet" in raw:
        path = str(_dict(raw["httpGet"], f"{key}.httpGet").get("path") or "/")
    elif not {"tcpSocket", "exec", "grpc"} & raw.keys():
        raise BundleError(f"{key} needs one of httpGet, tcpSocket, exec or grpc.")
    return Probe(
        path=path,
        initial_delay=_whole(raw, "initialDelaySeconds", 0, key),
        period=_whole(raw, "periodSeconds", 10, key, low=1),
        failures=_whole(raw, "failureThreshold", 3, key, low=1),
        successes=_whole(raw, "successThreshold", 1, key, low=1),
    )


def _pre_stop(container: dict, notes: list[str]) -> int:
    hook = _dict(_dict(container.get("lifecycle"), "lifecycle").get("preStop"), "lifecycle.preStop")
    if "sleep" in hook:
        return _whole(_dict(hook["sleep"], "preStop.sleep"), "seconds", 0, "preStop.sleep")
    if "exec" in hook:
        command = _list(_dict(hook["exec"], "preStop.exec").get("command"), "preStop.exec.command")
        found = re.search(r"\bsleep\s+(\d{1,5})\b", " ".join(str(part) for part in command))
        if found:
            return int(found.group(1))
    if hook:
        notes.append("The preStop hook has no sleep in it that can be read, so it counts as zero seconds.")
    return 0


def _autoscaler(docs: list[dict], name: str) -> Autoscaler | None:
    for doc in docs:
        if doc.get("kind") != "HorizontalPodAutoscaler":
            continue
        spec = _dict(doc.get("spec"), "HorizontalPodAutoscaler.spec")
        target = _dict(spec.get("scaleTargetRef"), "scaleTargetRef")
        if target.get("name") != name or target.get("kind") != "Deployment":
            continue
        percent = _whole(spec, "targetCPUUtilizationPercentage", None, "HorizontalPodAutoscaler.spec", 1, 100)
        for metric in _list(spec.get("metrics"), "HorizontalPodAutoscaler.spec.metrics"):
            resource = _dict(_dict(metric, "metrics item").get("resource"), "metrics.resource")
            if resource.get("name") == "cpu":
                aim = _dict(resource.get("target"), "metrics.resource.target")
                percent = _whole(aim, "averageUtilization", None, "metrics.resource.target", 1, 100)
        low = _whole(spec, "minReplicas", 1, "HorizontalPodAutoscaler.spec", 1, MAX_PODS)
        high = _whole(spec, "maxReplicas", None, "HorizontalPodAutoscaler.spec", 1, MAX_PODS)
        if high is None or high < low:
            raise BundleError("HorizontalPodAutoscaler.spec.maxReplicas must be set and not below minReplicas.")
        return Autoscaler(low, high, (percent or 80) / 100)
    return None


def _application(docs: list[dict], name: str) -> tuple[bool, bool, bool]:
    for doc in docs:
        if doc.get("kind") != "Application":
            continue
        spec = _dict(doc.get("spec"), "Application.spec")
        options = _list(_dict(spec.get("syncPolicy"), "syncPolicy").get("syncOptions"), "syncOptions")
        ignores = False
        for rule in _list(spec.get("ignoreDifferences"), "ignoreDifferences"):
            rule = _dict(rule, "ignoreDifferences item")
            if rule.get("kind") == "Deployment" and rule.get("name", name) == name:
                ignores |= "/spec/replicas" in _list(rule.get("jsonPointers"), "jsonPointers")
                ignores |= ".spec.replicas" in _list(rule.get("jqPathExpressions"), "jqPathExpressions")
        # Without RespectIgnoreDifferences the field is only hidden in the diff and still applied on sync.
        return True, ignores and "RespectIgnoreDifferences=true" in options, "ServerSideApply=true" in options
    return False, False, False


def deployment_index(docs: list[dict | None]) -> int:
    found = [i for i, doc in enumerate(docs) if doc and doc.get("kind") == "Deployment"]
    if not found:
        raise BundleError("There is no Deployment in this text. Paste the rendered manifest, not the Helm template.")
    if len(found) > 1:
        raise BundleError("There is more than one Deployment. Rehearse one at a time.")
    return found[0]


def parse(text: str) -> Bundle:
    every = documents(text)
    deployment = every[deployment_index(every)]
    docs = [d for d in every if d]
    notes: list[str] = []
    name = _dict(deployment.get("metadata"), "metadata").get("name")
    if not name:
        raise BundleError("The Deployment has no metadata.name.")
    name = str(name)
    spec = _dict(deployment.get("spec"), "spec")
    pod = _dict(_dict(spec.get("template"), "spec.template").get("spec"), "spec.template.spec")
    containers = _list(pod.get("containers"), "containers")
    if not containers:
        raise BundleError("The Deployment has no containers.")
    container = _dict(containers[0], "containers[0]")
    if len(containers) > 1:
        notes.append(f"Only the first container ({container.get('name')}) is rehearsed.")

    strategy = _dict(spec.get("strategy"), "spec.strategy")
    kind = strategy.get("type") or "RollingUpdate"
    if kind not in ("RollingUpdate", "Recreate"):
        raise BundleError("spec.strategy.type must be RollingUpdate or Recreate.")
    rolling = _dict(strategy.get("rollingUpdate"), "strategy.rollingUpdate")
    surge = _count_or_percent(rolling, "maxSurge")
    unavailable = _count_or_percent(rolling, "maxUnavailable")
    if kind == "RollingUpdate" and surge in (0, "0%") and unavailable in (0, "0%"):
        raise BundleError("Kubernetes refuses maxSurge 0 together with maxUnavailable 0.")
    min_ready = _whole(spec, "minReadySeconds", 0, "spec", high=3600)
    deadline = _whole(spec, "progressDeadlineSeconds", 600, "spec", low=1, high=3600)
    if deadline <= min_ready:
        raise BundleError("Kubernetes refuses a progressDeadlineSeconds that is not above minReadySeconds.")

    has_application, keeps, server_side = _application(docs, name)
    return Bundle(
        name=name,
        image=str(container.get("image") or ""),
        replicas=_whole(spec, "replicas", None, "spec", low=1, high=MAX_PODS),
        strategy=kind,
        surge=surge,
        unavailable=unavailable,
        min_ready=min_ready,
        deadline=deadline,
        readiness=_probe(container, "readinessProbe"),
        liveness=_probe(container, "livenessProbe"),
        startup=_probe(container, "startupProbe"),
        pre_stop=_pre_stop(container, notes),
        grace=_whole(pod, "terminationGracePeriodSeconds", 30, "spec.template.spec", high=3600),
        autoscaler=_autoscaler(docs, name),
        has_application=has_application,
        keeps_live_replicas=keeps,
        server_side_apply=server_side,
        has_pdb=any(d.get("kind") == "PodDisruptionBudget" for d in docs),
        notes=notes,
    )


def replicas_after_sync(before: Bundle, after: Bundle, live: int) -> int:
    """What spec.replicas becomes when Argo CD applies `after` over a Deployment now at `live`."""
    if after.keeps_live_replicas:
        return live
    if after.replicas is not None:
        return after.replicas
    if before.replicas is None:
        return live
    # Deleting an applied field resets it to the API default, which is 1, unless another writer owns it.
    if after.server_side_apply and live != before.replicas:
        return live
    return 1
