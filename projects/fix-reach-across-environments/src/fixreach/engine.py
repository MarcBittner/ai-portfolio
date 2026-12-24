"""Where a fix has arrived, why it has not, and the ordered changes that get it there."""

import copy
import difflib
import hashlib
import json
import re
from dataclasses import replace
from datetime import date, datetime, timedelta

import yaml

from fixreach.debver import compare
from fixreach.dockerfile import Build, final_build, parse_apt
from fixreach.workspace import Image, State, container_image, running_digests


class GateBlocked(Exception):
    pass


SEVERITY = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}


def short(digest: str) -> str:
    return digest.removeprefix("sha256:")[:10]


def open_advisories(state: State, image: Image) -> list[dict]:
    found = []
    for a in state.advisories:
        have = image.packages.get(a.package)
        if have is not None and (not a.fixed or compare(have, a.fixed) < 0):
            found.append({"id": a.id, "package": a.package, "installed": have, "fixed": a.fixed,
                          "severity": a.severity})
    return sorted(found, key=lambda f: (SEVERITY.get(f["severity"], 4), f["id"]))


def _ids(state: State, image: Image) -> set:
    return {(f["id"], f["package"]) for f in open_advisories(state, image)}


def by_digest(state: State, digest: str) -> Image | None:
    return next((i for i in state.images if i.digest == digest), None)


def newest(state: State, repository: str, tag: str | None = None) -> Image | None:
    found = [i for i in state.images if i.repository == repository and (tag is None or i.tag == tag)]
    return max(found, key=lambda i: (i.built, i.digest), default=None)


def resolve(state: State, ref: str) -> Image | None:
    name, _, digest = ref.partition("@")
    if digest:
        return by_digest(state, digest)
    head, colon, tag = name.rpartition(":")
    if colon and "/" not in tag:
        return newest(state, head, tag)
    return newest(state, name)


# ---- builds -----------------------------------------------------------------


def _dir(state: State, name: str) -> str:
    return f"bases/{name}" if name in state.bases else f"repos/{name}"


def _dockerfile(state: State, name: str) -> Build | None:
    text = state.files.get(f"{_dir(state, name)}/Dockerfile")
    return final_build(text) if text is not None else None


def _signed(state: State, name: str) -> bool:
    if name in state.bases:
        return True
    workflow = state.files.get(f"repos/{name}/.github/workflows/build.yml", "")
    uses = re.findall(r"^[ \t]*(?:- )?uses:[ \t]*[\"']?([^\s\"'#]+)", workflow, re.MULTILINE)
    return state.platform.shared_workflow in uses


def simulate(state: State, name: str, no_cache: bool = False) -> Image | None:
    """What the image would contain if built now, with Docker's layer cache rule."""
    build = _dockerfile(state, name)
    base = resolve(state, build.base) if build else None
    if base is None:
        return None
    previous = newest(state, state.repository(name))
    reusable = previous is not None and not no_cache and previous.base == base.digest
    packages, cache_hit = dict(base.packages), False
    for position, command in enumerate(build.installs):
        upgrade, wanted = parse_apt(command)
        reusable = reusable and position < len(previous.installs) and previous.installs[position] == command
        cache_hit = cache_hit or reusable
        if upgrade:
            source = previous.packages if reusable else state.apt
            packages = {package: source.get(package, have) for package, have in packages.items()}
        for package, version in wanted:
            if reusable and package in previous.packages:
                packages[package] = previous.packages[package]
            else:
                packages[package] = version or state.apt.get(package, packages.get(package, "0"))
    signed = _signed(state, name)
    content = [state.repository(name), base.digest, build.installs, sorted(packages.items()), signed]
    digest = "sha256:" + hashlib.sha256(json.dumps(content).encode()).hexdigest()
    return Image(repository=state.repository(name), tag=f"sha-{digest[7:14]}", digest=digest, built="2000-01-01T00:00",
                 base=base.digest, signed=signed, cache_hit=cache_hit, installs=build.installs, packages=packages)


def _build(state: State, name: str, no_cache: bool = False) -> Image | None:
    image = simulate(state, name, no_cache)
    if image is None:
        return None
    previous = newest(state, image.repository)
    if previous:
        same = ("base", "installs", "packages", "signed")
        if all(getattr(previous, k) == getattr(image, k) for k in same):
            return previous
        if name in state.bases:
            image.tag = previous.tag
    latest = max((i.built for i in state.images), default="2000-01-01")
    today = datetime.combine(state.platform.today or date.today(), datetime.min.time())
    moment = max(datetime.fromisoformat(latest) + timedelta(minutes=1), today)
    image.built = moment.isoformat(timespec="minutes")
    state.images = [i for i in state.images if i.digest != image.digest] + [image]
    return image


# ---- environments -----------------------------------------------------------


def _entry(state: State, env: str, name: str) -> dict | None:
    entry = state.values[env]["services"].get(name)
    return entry["image"] if entry else None


def _record(state: State, name: str, digest: str) -> Image | None:
    repository = state.repository(name)
    return next((i for i in state.images if i.digest == digest and i.repository == repository), None)


def _declared(state: State, env: str, name: str) -> str:
    """The digest git asks for, which is not proof that a pod runs it."""
    entry = _entry(state, env, name)
    return entry.get("digest", "") if entry else ""


def running(state: State, env: str, name: str) -> Image | None:
    """The one recorded image every pod of this service runs, or None."""
    digests = state.running[env].get(name, [])
    return _record(state, name, digests[0]) if len(digests) == 1 else None


def _settled(state: State, env: str, name: str, image: Image) -> bool:
    return state.running[env].get(name) == [image.digest] and _declared(state, env, name) == image.digest


def cell(state: State, env: str, name: str) -> dict:
    digests = state.running[env].get(name, [])
    result = {"digests": digests, "git": _declared(state, env, name), "open": []}
    if not digests:
        if _entry(state, env, name) is None:
            return {"state": "absent", **result}
        return {"state": "unproven", **result, "why": "no pod reports a running image"}
    images = [_record(state, name, d) for d in digests]
    for image in images:
        result["open"] += [f for f in (open_advisories(state, image) if image else []) if f not in result["open"]]
    if result["open"]:
        return {"state": "exposed", **result}
    if None in images:
        return {"state": "unproven", **result, "why": "that digest has no registry record"}
    return {"state": "clean", **result}


def _source(state: State, name: str, env: str) -> tuple[Image | None, str | None]:
    """The image an environment may take: what the environment before it runs, or the newest build."""
    envs = state.platform.environments
    for earlier in reversed(envs[: envs.index(env)]):
        if _entry(state, earlier, name) is not None or name in state.running[earlier]:
            return running(state, earlier, name), earlier
    return newest(state, state.repository(name)), None


def _gate(state: State, name: str, env: str) -> Image:
    image, earlier = _source(state, name, env)
    if _entry(state, env, name) is None:
        raise GateBlocked(f"envs/{env}/values.yaml does not list {name}")
    if image is None:
        raise GateBlocked(f"the pods in {earlier} do not all run one recorded image, so nothing can be promoted from it"
                          if earlier else "no build of this service is recorded")
    if _settled(state, env, name, image):
        ahead = f"; {earlier} must take the newer build first" if earlier else ""
        raise GateBlocked(f"{env} already runs {short(image.digest)}{ahead}")
    if not image.signed:
        raise GateBlocked(f"{short(image.digest)} has no signature or provenance, "
                          "because it was not built by the shared workflow")
    current = running(state, env, name)
    if current and _ids(state, image) - _ids(state, current):
        raise GateBlocked(f"{short(image.digest)} would bring back an advisory that {env} does not have")
    return image


def _deploy(state: State, name: str, env: str, image: Image) -> str:
    """Commits the digest to git when it is not there yet, syncs, and replaces the pods."""
    synced_only = _declared(state, env, name) == image.digest
    _entry(state, env, name).update(repository=image.repository, tag=image.tag, digest=image.digest)
    registry, pods = state.platform.registry, state.pods[env]
    status = {"image": f"{image.repository}:{image.tag}", "imageID": f"{image.repository}@{image.digest}"}
    if name in state.running[env]:
        for pod in pods["items"]:
            for container in (pod.get("status") or {}).get("containerStatuses") or []:
                if (container_image(container, registry) or ("",))[0] == name:
                    container.update(status)
    else:
        pods["items"].append({"metadata": {"name": name, "namespace": env},
                              "status": {"phase": "Running", "containerStatuses": [{"name": name, **status}]}})
    state.running[env] = running_digests(pods, registry)
    if synced_only:
        return f"Sync {name} {short(image.digest)} in {env}, already named in git"
    return f"Promote {name} {short(image.digest)} to {env}"


def _dump(state: State, before: State) -> State:
    if state.images != before.images:
        records = [i.model_dump() for i in state.images]
        state.files["registry.json"] = json.dumps({"images": records}, indent=1)
    for env, doc in state.values.items():
        if doc != before.values[env]:
            state.files[f"envs/{env}/values.yaml"] = yaml.safe_dump(doc, sort_keys=False)
        if state.pods[env] != before.pods[env]:
            state.files[f"envs/{env}/pods.json"] = json.dumps(state.pods[env], indent=1)
    return state


def _clone(state: State) -> State:
    return copy.deepcopy(state)


def _trial(state: State) -> State:
    """A copy to edit and build in. It never deploys, so the environments are shared."""
    return replace(state, files=dict(state.files), images=list(state.images))


def promote(state: State, name: str, env: str) -> tuple[State, str]:
    if env not in state.values:
        raise GateBlocked(f"there is no environment called {env}")
    new = _clone(state)
    title = _deploy(new, name, env, _gate(new, name, env))
    return _dump(new, state), title


# ---- diagnosis --------------------------------------------------------------


def _repinned(state: State, name: str) -> tuple[str, str] | None:
    """The service Dockerfile with stale digest and version pins moved to fixed ones."""
    path = f"repos/{name}/Dockerfile"
    text = state.files.get(path)
    if text is None:
        return None
    build = final_build(text)
    new = text
    ref, _, digest = build.base.partition("@")
    pinned = by_digest(state, digest) if digest else None
    if pinned:
        latest = resolve(state, ref) if ":" in ref.rsplit("/", 1)[-1] else newest(state, ref, pinned.tag)
        if latest and _ids(state, latest) < _ids(state, pinned):
            new = new.replace(digest, latest.digest)
    for command in build.installs:
        for package, version in parse_apt(command)[1]:
            fixes = [a.fixed for a in state.advisories if a.package == package and a.fixed]
            if version and any(compare(version, f) < 0 for f in fixes) and package in state.apt:
                new = new.replace(f"{package}={version}", f"{package}={state.apt[package]}")
    return (path, new) if new != text else None


def _base_chain(state: State, name: str) -> list[str]:
    """The team's own base images under a service or base, deepest first."""
    chain: list[str] = []
    build = _dockerfile(state, name)
    while build:
        repo = build.base.partition("@")[0]
        head, colon, tag = repo.rpartition(":")
        if colon and "/" not in tag:
            repo = head
        parent = repo.removeprefix(state.platform.registry + "/")
        if parent == repo or parent not in state.bases or parent in chain:
            break
        chain.insert(0, parent)
        build = _dockerfile(state, parent)
    return chain


def diagnose(state: State, name: str) -> str:
    cells = [cell(state, env, name) for env in state.platform.environments]
    exposed = [c for c in cells if c["state"] == "exposed"]
    if not exposed:
        if any(c["state"] == "unproven" for c in cells):
            return "unproven"
        return "drift" if any(c["digests"] and c["digests"] != [c["git"]] for c in cells) else "ok"
    named = [_record(state, name, c["git"]) for c in exposed]
    if all(image and not _ids(state, image) for image in named):
        return "unsynced"
    latest = newest(state, state.repository(name))
    if latest and not _ids(state, latest):
        return "promote" if latest.signed else "unsigned"
    cached, fresh = simulate(state, name), simulate(state, name, no_cache=True)
    if cached is None:
        return "unknown"
    if not _ids(state, cached):
        return "rebuild"
    if not _ids(state, fresh):
        return "cache"
    trial = _trial(state)
    edit = _repinned(trial, name)
    if edit:
        trial.files[edit[0]] = edit[1]
        if not _ids(trial, simulate(trial, name, no_cache=True)):
            return "pinned"
    for base in _base_chain(trial, name):
        _build(trial, base, no_cache=True)
    edit = _repinned(trial, name)
    if edit:
        trial.files[edit[0]] = edit[1]
    if not _ids(trial, simulate(trial, name, no_cache=True)):
        return "base"
    if any(not f["fixed"] for f in open_advisories(state, fresh)):
        return "nofix"
    return "blocked"


EXPLAIN = {
    "ok": (
        "No open advisory in any environment.",
        "Nothing to do.",
    ),
    "drift": (
        "The pods are clear today, but they do not run the digest git names, so the next sync can change that.",
        "Write the running digest to git.",
    ),
    "unsynced": (
        "Git already names the fixed digest, but the pods still run the old one.",
        "Sync the application in Argo CD and check the pods again.",
    ),
    "promote": (
        "A fixed, signed image was built, but it was never promoted all the way.",
        "Promote that digest, one environment at a time.",
    ),
    "rebuild": (
        "The shared base has the fix, but this service has not been built since.",
        "Rebuild, then promote.",
    ),
    "cache": (
        (
            "Rebuilding changes nothing: the base digest and the install line are the same, so Docker reuses the "
            "old layer."
        ),
        "Rebuild with --no-cache, then promote.",
    ),
    "pinned": (
        "The Dockerfile pins an old digest or version, so a rebuild brings the old package back.",
        "Change the pin in a pull request, rebuild, then promote.",
    ),
    "base": (
        "The shared base image itself has not picked up the fix.",
        "Rebuild the base first, then this service.",
    ),
    "unsigned": (
        (
            "A fixed image exists, but the repository's own workflow built it without a signature, so the gate "
            "refuses it."
        ),
        "Move the repository to the shared workflow, rebuild, then promote.",
    ),
    "unproven": (
        "No registry record matches what the pods run, so nobody can say what is inside.",
        "Promote a recorded build by digest.",
    ),
    "nofix": (
        "No fixed version is published for at least one advisory.",
        "Accept the risk with an end date, or remove the package.",
    ),
    "unknown": (
        "There is no Dockerfile or no registry record for the base image.",
        "Add the missing record.",
    ),
    "blocked": (
        "A fresh build from the latest base still contains the vulnerable version.",
        "Check the upstream base image and the package index.",
    ),
}


def _evidence(state: State, name: str) -> list[str]:
    lines = []
    build = _dockerfile(state, name)
    if build:
        lines.append(f"repos/{name}/Dockerfile line {build.base_line}: FROM {build.base}")
        base = resolve(state, build.base)
        if base:
            found = open_advisories(state, base)
            verdict = ", ".join(f"{f['package']} {f['installed']}" for f in found) or "no open advisory"
            latest = newest(state, base.repository, base.tag)
            age = "" if latest is None or latest.digest == base.digest else f" (newest is {short(latest.digest)})"
            lines.append(f"That is base {short(base.digest)}, built {base.built[:10]}{age}: {verdict}")
        for command in build.installs:
            lines.append(f"Own install line: RUN {command}")
    latest = newest(state, state.repository(name))
    if latest:
        found = open_advisories(state, latest)
        verdict = ", ".join(f"{f['package']} {f['installed']} (fixed in {f['fixed'] or 'no release'})"
                            for f in found) or "no open advisory"
        how = ("signed" if latest.signed else "not signed") + (", install layer from cache" if latest.cache_hit else "")
        lines.append(f"Newest build {short(latest.digest)}, {latest.built[:10]}, on base {short(latest.base)}, "
                     f"{how}: {verdict}")
    return lines


def evaluate(state: State) -> dict:
    envs = state.platform.environments
    services = []
    for name in state.services:
        code = diagnose(state, name)
        services.append({"name": name, "code": code, "why": EXPLAIN[code][0], "fix": EXPLAIN[code][1],
                         "cells": {env: cell(state, env, name) for env in envs},
                         "evidence": _evidence(state, name)})
    last = envs[-1]
    states = [s["cells"][last]["state"] for s in services]
    today = state.platform.today or date.today()
    ages = []
    for a in state.advisories:
        try:
            ages.append((today - date.fromisoformat(a.published)).days)
        except ValueError:
            pass
    return {
        "environments": envs,
        "headline": {"env": last, "exposed": states.count("exposed"), "unproven": states.count("unproven"),
                     "total": len(states) - states.count("absent"), "oldest_days": max(ages, default=None),
                     "today": today.isoformat()},
        "services": services,
        "advisories": [vars(a) for a in state.advisories],
    }


# ---- actions ----------------------------------------------------------------


def _step(kind: str, service: str, title: str, **more) -> dict:
    return {"kind": kind, "service": service, "title": title, **more}


def _helps(state: State, env: str, name: str, image: Image) -> bool:
    """Whether running this image would clear an advisory, or settle what an environment runs."""
    now = cell(state, env, name)
    if now["state"] == "exposed":
        return bool({(f["id"], f["package"]) for f in now["open"]} - _ids(state, image))
    return now["state"] == "unproven" or (now["state"] == "clean" and now["digests"] != [now["git"]])


def _promotions(state: State, names: list[str], blind: bool = False) -> list[dict]:
    """Blind takes whatever is newer and syncs only what it commits; otherwise each step must clear something."""
    steps = []
    for env in state.platform.environments:
        for name in names:
            if _entry(state, env, name) is None and name not in state.running[env]:
                continue
            source, _ = _source(state, name, env)
            if source and (_settled(state, env, name, source) or not (blind or _helps(state, env, name, source))):
                continue
            try:
                image = _gate(state, name, env)
            except GateBlocked as exc:
                steps.append(_step("refused", name, f"Gate refused {name} to {env}: {exc}", env=env))
                continue
            if blind and _declared(state, env, name) == image.digest:
                steps.append(_step("nochange", name, f"{name} in {env}: git already names {short(image.digest)}, "
                                   "so there is no commit and no sync", env=env))
                continue
            steps.append(_step("promote", name, _deploy(state, name, env, image), env=env))
    return steps


def shortcut(state: State) -> tuple[State, list[dict]]:
    """What teams usually try: rebuild everything with the cache on, then promote whatever passes."""
    new, steps = _clone(state), []
    for name in sorted(new.bases, key=lambda b: len(_base_chain(new, b))) + new.services:
        before = newest(new, new.repository(name))
        image = _build(new, name)
        if image and (before is None or image.digest != before.digest):
            steps.append(_step("build", name, f"Build {name}: {short(image.digest)}", no_cache=False))
    steps += _promotions(new, new.services, blind=True)
    return _dump(new, state), steps


def _edit(state: State, name: str, path: str, text: str, title: str) -> dict:
    diff = "".join(difflib.unified_diff(state.files.get(path, "").splitlines(keepends=True),
                                        text.splitlines(keepends=True), f"a/{path}", f"b/{path}", n=1))
    state.files[path] = text
    return _step("pr", name, title, diff=diff)


def _shared_jobs(workflow: str, shared: str) -> str:
    """Swaps the jobs block for a call to the shared workflow; name, triggers and permissions stay."""
    jobs = f"jobs:\n  build:\n    uses: {shared}\n    secrets: inherit\n"
    block = re.search(r"^jobs:.*\n?(?:(?:[ \t#].*)?\n)*(?:[ \t#].*)?", workflow, re.MULTILINE)
    if block:
        return workflow[: block.start()] + jobs + workflow[block.end() :]
    return (workflow or "name: build\non:\n  push:\n    branches: [main]\n").rstrip("\n") + "\n" + jobs


def run_plan(state: State) -> tuple[State, list[dict]]:
    """The smallest ordered change set: shared bases, pull requests, builds, then promotion by digest."""
    new, steps = _clone(state), []
    codes = {name: diagnose(new, name) for name in new.services}
    needed = [n for n, code in codes.items() if code != "ok"]

    bases = []
    for name in needed:
        if codes[name] == "base":
            bases += [b for b in _base_chain(new, name) if b not in bases]
    for base in bases:
        image = _build(new, base, no_cache=True)
        if image:
            steps.append(_step("base", base, f"Rebuild shared base {base} with --no-cache: {short(image.digest)}"))

    def reachable(name: str) -> bool:
        trial = _trial(new)
        edit = _repinned(trial, name)
        if edit:
            trial.files[edit[0]] = edit[1]
        best = simulate(trial, name, no_cache=True)
        return best is None or any(_helps(new, env, name, best) for env in new.platform.environments)

    buildable = [name for name in needed if reachable(name)]
    for name in buildable:
        edit = _repinned(new, name)
        fresh = simulate(new, name, no_cache=True)
        latest = newest(new, new.repository(name))
        if edit and (fresh is None or _ids(new, fresh)):
            steps.append(_edit(new, name, *edit, f"Pull request in {name}: move the old pin"))
        stale = latest is None or _ids(new, latest)
        unsigned = latest is not None and not latest.signed
        if (stale or unsigned) and not _signed(new, name) and _dockerfile(new, name):
            path = f"repos/{name}/.github/workflows/build.yml"
            workflow = _shared_jobs(new.files.get(path, ""), new.platform.shared_workflow)
            steps.append(_edit(new, name, path, workflow,
                               f"Pull request in {name}: build with the shared workflow"))

    for name in buildable:
        latest, fresh = newest(new, new.repository(name)), simulate(new, name, no_cache=True)
        if fresh is None:
            continue
        better = latest is None or _ids(new, fresh) < _ids(new, latest) or (fresh.signed and not latest.signed)
        if better:
            no_cache = _ids(new, simulate(new, name)) != _ids(new, fresh)
            image = _build(new, name, no_cache)
            flag = " with --no-cache" if no_cache else ""
            steps.append(_step("build", name, f"Build {name}{flag}: {short(image.digest)}", no_cache=no_cache))

    steps += _promotions(new, needed)
    left: dict[str, list[str]] = {}
    for name in needed:
        left.setdefault(diagnose(new, name), []).append(name)
    left.pop("ok", None)
    for code, names in left.items():
        listed = ", ".join(names)
        steps.append(_step("cannot", listed, f"{EXPLAIN[code][0]} {EXPLAIN[code][1]} Affects: {listed}"))
    return _dump(new, state), steps
