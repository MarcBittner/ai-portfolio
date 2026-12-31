"""Reads a GitHub Actions workflow, times its job graph and writes the changes that shorten or harden a release."""

from __future__ import annotations

import copy
import difflib
import re

import yaml

MAX_TEXT = 60_000
MAX_JOBS = 60
MAX_STEPS = 60
SETUP = 0.5
SHARDS = 4

# Estimated minutes per kind of step. The page shows them and lets a job's time be typed over.
MINUTES = {"e2e": 12, "test": 14, "image": 9, "scan": 4, "infra": 5, "install": 3, "lint": 2, "push": 2, "deploy": 3, "wait": 1, "other": 0.5}
KUBECTL = r"kubectl(?:\s+(?:-n|--namespace|--context)[ =]\S+)*\s+"
PATTERNS = [
    ("e2e", r"playwright|cypress|e2e|end.to.end|integration.test"),
    ("image", r"docker (buildx )?build(?!x? *prune)|docker/build-push-action"),
    ("test", r"\bpytest\b|\bjest\b|\bvitest\b|(npm|yarn|pnpm) (run )?test|go test|mvn .*(test|verify)|gradle.* test"),
    ("scan", r"trivy|grype|snyk|semgrep|codeql|checkov|tfsec|gitleaks"),
    ("wait", KUBECTL + r"rollout status"),
    ("deploy", KUBECTL + r"(apply|set image|rollout restart)|helm (upgrade|install)|ecs (update-service|deploy)|aws-actions/amazon-ecs-deploy|"
               r"aws (lambda update|s3 sync|cloudformation deploy|deploy )|argocd app sync"),
    ("infra", r"terraform (plan|apply)|cdk (deploy|synth)|sam deploy"),
    ("push", r"docker push"),
    ("install", r"pip install|npm (ci|install)\b|yarn install|pnpm install|go mod download"),
    ("lint", r"\bruff\b|flake8|eslint|hadolint|golangci|\blint\b|terraform (fmt|validate)"),
]
CHECKS = {"test", "e2e", "scan", "lint"}
SHARDABLE = re.compile(r"(\bpytest\b|\bjest\b|\bvitest run\b)")


class Unreadable(ValueError):
    pass


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise Unreadable("YAML anchors and aliases are not read here. Write the block out in full.")
        return super().compose_node(parent, index)


# `on`, `yes` and `off` stay words, as GitHub reads them.
_Loader.yaml_implicit_resolvers = {
    k: [(t, r) for t, r in v if t != "tag:yaml.org,2002:bool"] for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF"))


class _Dumper(yaml.SafeDumper):
    pass


_Dumper.yaml_implicit_resolvers = _Loader.yaml_implicit_resolvers
_Dumper.add_representer(str, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, style="|" if "\n" in s else None))


def dump(doc: dict) -> str:
    return yaml.dump(doc, Dumper=_Dumper, sort_keys=False, width=1000)


def load(text: str) -> dict:
    if len(text) > MAX_TEXT:
        raise Unreadable(f"pipeline: longer than {MAX_TEXT} characters.")
    try:
        doc = yaml.load(text, Loader=_Loader)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise Unreadable(f"pipeline: not YAML{f' (line {mark.line + 1})' if mark else ''}.") from None
    except RecursionError:
        raise Unreadable("pipeline: nested too deeply.") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("jobs"), dict) or not doc["jobs"]:
        raise Unreadable("pipeline: no `jobs:` found. Paste a GitHub Actions workflow file.")
    jobs = doc["jobs"]
    if len(jobs) > MAX_JOBS:
        raise Unreadable(f"pipeline: more than {MAX_JOBS} jobs.")
    for name, job in jobs.items():
        if not isinstance(job, dict):
            raise Unreadable(f"jobs.{name}: not a mapping.")
        steps = job.get("steps", [])
        if not isinstance(steps, list) or len(steps) > MAX_STEPS or not all(isinstance(s, dict) for s in steps):
            raise Unreadable(f"jobs.{name}.steps: must be a list of at most {MAX_STEPS} steps.")
        for need in needs(job):
            if need not in jobs:
                raise Unreadable(f"jobs.{name}.needs: there is no job named {need}.")
    order(jobs)
    return doc


def needs(job: dict) -> list[str]:
    n = job.get("needs", [])
    return [n] if isinstance(n, str) else [str(x) for x in n] if isinstance(n, list) else []


def order(jobs: dict) -> list[str]:
    done: list[str] = []
    while len(done) < len(jobs):
        ready = [n for n, j in jobs.items() if n not in done and all(x in done for x in needs(j))]
        if not ready:
            raise Unreadable("jobs: the `needs` entries go in a circle.")
        done += ready
    return done


def ancestors(jobs: dict, name: str) -> set[str]:
    seen: set[str] = set()
    todo = needs(jobs[name])
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n)
            todo += needs(jobs[n])
    return seen


def steps_of(job: dict) -> list[dict]:
    return job.get("steps", [])


def text_of(step: dict) -> str:
    return f"{step.get('uses', '')}\n{step.get('run', '')}"


def kinds(step: dict) -> list[str]:
    body = text_of(step)
    found = [k for k, p in PATTERNS if re.search(p, body, re.I)]
    return found or ["other"]


def job_kinds(job: dict) -> set[str]:
    return {k for s in steps_of(job) for k in kinds(s)}


def with_of(step: dict) -> dict:
    w = step.get("with")
    return w if isinstance(w, dict) else {}


def shards(job: dict) -> int:
    strategy = job.get("strategy")
    matrix = strategy.get("matrix") if isinstance(strategy, dict) else None
    s = matrix.get("shard") if isinstance(matrix, dict) else None
    return len(s) if isinstance(s, list) and s else 1


def job_minutes(job: dict, cache_share: float) -> float:
    cached_setup = any("setup-" in str(s.get("uses", "")) and with_of(s).get("cache") for s in steps_of(job))
    total = SETUP
    for step in steps_of(job):
        if "failure()" in str(step.get("if", "")):
            continue
        found = kinds(step)
        for k in found:
            m = MINUTES[k]
            if k == "image" and with_of(step).get("cache-from"):
                m *= cache_share
            if k == "install" and cached_setup:
                m *= cache_share
            if k in ("test", "e2e") and SHARDABLE.search(text_of(step)):
                m /= shards(job)
            total += m
    return round(total, 2)


def schedule(doc: dict, cache_share: float, typed: dict[str, float]) -> dict:
    jobs = doc["jobs"]
    rows: dict[str, dict] = {}
    for name in order(jobs):
        job = jobs[name]
        estimate = job_minutes(job, cache_share)
        start = max((rows[n]["end"] for n in needs(job)), default=0.0)
        length = typed.get(name, estimate)
        rows[name] = {"job": name, "start": round(start, 2), "minutes": round(length, 2), "end": round(start + length, 2),
                      "needs": needs(job), "shards": shards(job), "critical": False}
    total = max(r["end"] for r in rows.values())
    last = max(rows.values(), key=lambda r: r["end"])
    while last:
        last["critical"] = True
        last = max((rows[n] for n in last["needs"]), key=lambda r: r["end"], default=None)
    return {"total": round(total, 1), "compute": round(sum(r["minutes"] * r["shards"] for r in rows.values()), 1), "jobs": list(rows.values())}


def _only_checks(job: dict) -> bool:
    k = job_kinds(job)
    return bool(k & CHECKS) and not k & {"deploy", "push", "infra"}


def change_parallel(doc: dict) -> list[str]:
    jobs, notes, before = doc["jobs"], [], {n: ancestors(doc["jobs"], n) for n in doc["jobs"]}
    for name, job in jobs.items():
        if not _only_checks(job):
            continue
        body = str(job)
        if "download-artifact" in body:
            continue
        drop = [n for n in needs(job) if _only_checks(jobs[n]) and f"needs.{n}." not in body]
        if not drop:
            continue
        keep = [n for n in needs(job) if n not in drop]
        keep += [g for n in drop for g in needs(jobs[n]) if g not in keep]
        if keep:
            job["needs"] = keep
        else:
            job.pop("needs", None)
        notes.append(f"{name} no longer waits for {', '.join(drop)}: it uses no output or file from there.")
    # Whatever waited for a check before still waits for it.
    for name in order(jobs):
        if _only_checks(jobs[name]):
            continue
        lost = [n for n in before[name] - ancestors(jobs, name)]
        if lost:
            jobs[name]["needs"] = needs(jobs[name]) + sorted(lost)
            notes.append(f"{name} now names {', '.join(sorted(lost))} itself, so no gate is lost.")
    return notes


BUILD_LINE = re.compile(r"^\s*docker (?:buildx )?build\s+(.*?)\s*$")


def _build_tag(step: dict) -> str | None:
    if "docker/build-push-action" in str(step.get("uses", "")):
        return str(with_of(step).get("tags", "")).strip() or None
    m = re.search(r"docker (?:buildx )?build\b.*?(?:-t|--tag)[ =](\"[^\"]+\"|(?:\$\{\{.*?\}\}|[^\s\"])+)", str(step.get("run", "")))
    return m.group(1).strip('"') if m else None


def change_reuse(doc: dict) -> list[str]:
    jobs, notes = doc["jobs"], []
    for name in order(jobs):
        job = jobs[name]
        if "deploy" not in job_kinds(job):
            continue
        earlier = [s for a in ancestors(jobs, name) for s in steps_of(jobs[a]) if "image" in kinds(s)]
        pushed = {_build_tag(s) for s in earlier} - {None}
        for step in list(steps_of(job)):
            lines = [x for x in str(step.get("run", "")).splitlines() if x.strip()]
            only_build = lines and all(BUILD_LINE.match(x) or x.strip().startswith("docker push") for x in lines)
            if only_build and _build_tag(step) in pushed:
                job["steps"].remove(step)
                notes.append(f"{name} deploys the image an earlier job already built, {_build_tag(step)}, and does not build it again.")
    return notes


def change_cache(doc: dict) -> list[str]:
    notes = []
    for name, job in doc["jobs"].items():
        steps = steps_of(job)
        for i, step in enumerate(steps):
            uses = str(step.get("uses", ""))
            if "docker/build-push-action" in uses and not with_of(step).get("cache-from"):
                step["with"] = {**with_of(step), "cache-from": "type=gha", "cache-to": "type=gha,mode=max"}
                notes.append(f"{name}: the image build keeps its layers between runs.")
                continue
            tag = _build_tag(step)
            lines = [x.strip() for x in str(step.get("run", "")).splitlines() if x.strip()]
            simple = lines and all(re.fullmatch(r"docker (buildx )?build (-t|--tag) \S.*? \.|docker push .+", x) for x in lines)
            if tag and simple:
                new = {"uses": "docker/build-push-action@v6",
                       "with": {"context": ".", "tags": tag, "push": any(x.startswith("docker push") for x in lines) or
                                any("docker push" in str(s.get("run", "")) for s in steps),
                                "cache-from": "type=gha", "cache-to": "type=gha,mode=max"}}
                if step.get("name"):
                    new = {"name": step["name"], **new}
                for key in ("if", "env"):
                    if key in step:
                        new[key] = step[key]
                steps[i] = new
                steps.insert(i, {"uses": "docker/setup-buildx-action@v3"})
                notes.append(f"{name}: the image build keeps its layers between runs.")
                break
        if "install" in job_kinds(job):
            for step in steps:
                uses = str(step.get("uses", ""))
                tool = "pip" if "setup-python" in uses else "npm" if "setup-node" in uses else None
                if tool and not with_of(step).get("cache"):
                    step["with"] = {**with_of(step), "cache": tool}
                    notes.append(f"{name}: downloaded {tool} packages are kept between runs.")
    return notes


def change_shards(doc: dict) -> list[str]:
    notes = []
    for name, job in doc["jobs"].items():
        if "strategy" in job:
            continue
        for step in steps_of(job):
            run = str(step.get("run", ""))
            lines = run.splitlines()
            hits = [i for i, x in enumerate(lines) if re.match(r"\s*(npx )?(pytest|jest|vitest run)\b", x) and not x.rstrip().endswith("\\")]
            if len(hits) != 1:
                continue
            i = hits[0]
            part = f"--splits {SHARDS} --group ${{{{ matrix.shard }}}}" if "pytest" in lines[i] else f"--shard=${{{{ matrix.shard }}}}/{SHARDS}"
            lines[i] = f"{lines[i]} {part}"
            if "pytest" in lines[i]:
                lines.insert(0, "pip install pytest-split")
            step["run"] = "\n".join(lines)
            job["strategy"] = {"fail-fast": False, "matrix": {"shard": list(range(1, SHARDS + 1))}}
            notes.append(f"{name}: the tests run in {SHARDS} parts at the same time.")
            break
    return notes


def change_oidc(doc: dict) -> list[str]:
    notes = []
    for name, job in doc["jobs"].items():
        for step in steps_of(job):
            w = with_of(step)
            if "configure-aws-credentials" in str(step.get("uses", "")) and "aws-access-key-id" in w:
                kept = {k: v for k, v in w.items() if k not in ("aws-access-key-id", "aws-secret-access-key", "aws-session-token")}
                step["with"] = {"role-to-assume": "${{ vars.AWS_DEPLOY_ROLE }}", **kept}
                job["permissions"] = {**(job["permissions"] if isinstance(job.get("permissions"), dict) else {"contents": "read"}),
                                      "id-token": "write"}
                notes.append(f"{name}: a short-lived AWS role replaces the stored access key. The role and its trust policy must exist first.")
    return notes


def change_rollout(doc: dict) -> list[str]:
    notes = []
    for name, job in doc["jobs"].items():
        steps = steps_of(job)
        body = "\n".join(str(s.get("run", "")) for s in steps)
        if not re.search(KUBECTL + r"(apply|set image)", body) or re.search(r"rollout\s+status", body):
            continue
        m = re.search(r"(deployment/[\w.-]+)", body)
        target = m.group(1) if m else "deployment/${{ vars.DEPLOYMENT }}"
        ns = re.search(r"(?:-n|--namespace)[ =]([\w-]+)", body)
        flag = f" -n {ns.group(1)}" if ns else ""
        steps.append({"name": "Wait until the new pods are ready", "run": f"kubectl rollout status {target}{flag} --timeout=5m"})
        steps.append({"name": "Go back if they are not", "if": "failure()", "run": f"kubectl rollout undo {target}{flag}"})
        notes.append(f"{name}: the job now fails and goes back when the new pods of {target} do not become ready.")
    return notes


def change_concurrency(doc: dict) -> list[str]:
    if "concurrency" in doc:
        return []
    doc["concurrency"] = {"group": "${{ github.workflow }}-${{ github.ref }}",
                          "cancel-in-progress": "${{ github.ref != 'refs/heads/main' }}"}
    return ["One run per branch at a time: an old pull request run is stopped, a run on main is never cut off."]


CHANGES = [
    ("parallel", "Run the checks side by side", "speed", change_parallel),
    ("shards", "Split the tests into four parts", "speed", change_shards),
    ("reuse", "Build once, deploy that image", "speed", change_reuse),
    ("cache", "Keep build layers and packages", "speed", change_cache),
    ("oidc", "No stored AWS key", "safety", change_oidc),
    ("rollout", "Wait for the pods, or go back", "safety", change_rollout),
    ("concurrency", "No two releases at once", "safety", change_concurrency),
]


def apply(doc: dict, picked: list[str]) -> tuple[dict, list[str]]:
    out, notes = copy.deepcopy(doc), []
    for key, _, _, fn in CHANGES:
        if key in picked:
            notes += fn(out)
    return out, notes


def plan(text: str, picked: list[str], cache_percent: int, typed: dict[str, float]) -> dict:
    unknown = [p for p in picked if p not in {c[0] for c in CHANGES}]
    if unknown:
        raise Unreadable(f"apply: unknown change {unknown[0][:40]}.")
    doc = load(text)
    share = cache_percent / 100
    before = schedule(doc, share, typed)
    after_doc, notes = apply(doc, picked)
    # A typed time belongs to the job as it is today, so a changed job is scaled by the change in its estimate.
    scaled = {
        n: round(t * job_minutes(after_doc["jobs"][n], share) / job_minutes(doc["jobs"][n], share), 2)
        for n, t in typed.items() if n in doc["jobs"]
    }
    after = schedule(after_doc, share, scaled)
    changes = []
    for key, title, kind, fn in CHANGES:
        trial = copy.deepcopy(doc)
        found = fn(trial)
        alone_typed = {
            n: round(t * job_minutes(trial["jobs"][n], share) / job_minutes(doc["jobs"][n], share), 2)
            for n, t in typed.items() if n in doc["jobs"]
        }
        saves = round(before["total"] - schedule(trial, share, alone_typed)["total"], 1)
        changes.append({"id": key, "title": title, "kind": kind, "applies": bool(found), "saves": saves, "on": key in picked and bool(found)})
    diff = "".join(difflib.unified_diff(dump(doc).splitlines(True), dump(after_doc).splitlines(True), "today.yml", "proposed.yml"))
    deploys = [n for n, j in after_doc["jobs"].items() if "deploy" in job_kinds(j)]
    gates = []
    for d in deploys:
        if d in doc["jobs"]:
            had = sorted(a for a in ancestors(doc["jobs"], d) if job_kinds(doc["jobs"][a]) & CHECKS)
            has = sorted(a for a in ancestors(after_doc["jobs"], d) if job_kinds(after_doc["jobs"][a]) & CHECKS)
            gates.append({"job": d, "before": had, "after": has, "kept": set(had) <= set(has)})
    return {"before": before, "after": after, "changes": changes, "notes": notes, "diff": diff, "proposed": dump(after_doc), "gates": gates}
