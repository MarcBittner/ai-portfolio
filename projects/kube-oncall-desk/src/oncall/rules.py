"""Deterministic triage rules.

Every rule reads the rendered evidence (pods, events, logs, helm history, cloud
readouts), never the hidden spec, so it reasons from the same artefacts a person
would. A rule either matches with the exact evidence lines that triggered it, or
reports why it was ruled out. Code decides the diagnosis; nothing here calls a model.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from .cluster import Snapshot


def find_ref(snap: Snapshot, section: str, needle: str) -> dict | None:
    for sec in snap.sections:
        if sec["id"] == section or (section.endswith("*") and sec["id"].startswith(section[:-1])):
            for i, line in enumerate(sec["lines"]):
                if needle in line:
                    return {"section": sec["id"], "line": i, "text": line.strip()}
    return None


def _refs(*items):
    return [r for r in items if r]


@dataclass
class Rule:
    id: str
    title: str
    family: str
    check: Callable[[Snapshot], tuple[bool, dict, list, str]]
    fix: str
    reply: str
    prevent: str
    verify: str
    generic: bool = False


def _all_logs(s: Snapshot):
    for name, lines in s.logs.items():
        for ln in lines:
            yield name, ln


def r_missing_env(s):
    crash = [p for p in s.pods if "Crash" in p["status"] or p["status"] == "Error"]
    pat = re.compile(r"KeyError: '(\w+)'|environment variable (\w+) (?:is )?(?:not set|required)|missing required env(?:ironment)? (?:var(?:iable)? )?(\w+)")
    for name, ln in _all_logs(s):
        m = pat.search(ln)
        if m and crash:
            var = next(g for g in m.groups() if g)
            refs = _refs(find_ref(s, "pods", "CrashLoopBackOff"), find_ref(s, "logs:*", ln.strip()[:40]),
                         find_ref(s, "deploy", "env:") if var not in s.extra.get("env_names", []) else None)
            return True, {"var": var, "pod": crash[0]["name"], "exit": crash[0]["exit_code"]}, refs, ""
    return False, {}, [], "No log line names a missing variable or key."


def r_generic_crash(s):
    crash = [p for p in s.pods if "Crash" in p["status"] and p["exit_code"] == 1]
    if crash:
        return True, {"pod": crash[0]["name"], "exit": 1}, _refs(find_ref(s, "pods", "CrashLoopBackOff")), ""
    return False, {}, [], "No pod is crash-looping with exit code 1."


def r_oom(s):
    hit = [p for p in s.pods if p["reason"] == "OOMKilled" or p["exit_code"] == 137]
    if not hit:
        codes = sorted({str(p["exit_code"]) for p in s.pods if p["exit_code"] is not None})
        return False, {}, [], "No last-termination reason OOMKilled / exit 137" + (f" (saw exit {', '.join(codes)})." if codes else ".")
    p = hit[0]
    refs = _refs(find_ref(s, "describe", "OOMKilled"), find_ref(s, "events", "OOMKilling"), find_ref(s, "top", p["name"]))
    return True, {"pod": p["name"], "limit": s.extra.get("lim_mi"), "need": s.extra.get("need_mi"), "restarts": p["restarts"]}, refs, ""


def r_pull_notfound(s):
    for e in s.events:
        if e["reason"] == "Failed" and re.search(r"not found|manifest unknown|NotFound", e["msg"]):
            m = re.search(r'image "([^"]+)"', e["msg"])
            img = m.group(1) if m else ""
            refs = _refs(find_ref(s, "events", "not found"), find_ref(s, "ecr", "(no tag"), find_ref(s, "pods", "ImagePullBackOff"))
            return True, {"image": img, "tag": img.rsplit(":", 1)[-1], "tags": s.extra.get("tags", [])}, refs, ""
    return False, {}, [], "No pull error says the tag or manifest is missing."


def r_pull_auth(s):
    for e in s.events:
        if re.search(r"no basic auth credentials|unauthorized|authorization failed|denied: ", e["msg"], re.I) and "pull" in e["msg"].lower():
            return True, {"image": ""}, _refs(find_ref(s, "events", e["msg"][:30])), ""
    return False, {}, [], "Pull errors are not authentication errors (no 'unauthorized' or 'no basic auth credentials')."


def r_pending_cpu(s):
    pend = [p for p in s.pods if p["status"] == "Pending"]
    sched = [e for e in s.events if e["reason"] == "FailedScheduling" and "Insufficient cpu" in e["msg"]]
    if pend and sched:
        ceiling = any("max node group size reached" in e["msg"] for e in s.events)
        refs = _refs(find_ref(s, "events", "Insufficient cpu"), find_ref(s, "events", "max node group size"), find_ref(s, "nodegroup", "maxSize"), find_ref(s, "quota", "Needed"))
        return True, {"count": len(pend), "ceiling": ceiling, "node_max": s.extra.get("node_max"), "cpu": s.extra.get("cpu_req_m")}, refs, ""
    return False, {}, [], "No pod is Pending with FailedScheduling: Insufficient cpu."


def r_helm_pending(s):
    last = s.helm[-1] if s.helm else None
    if last and last["status"].startswith("pending-"):
        refs = _refs(find_ref(s, "helm", last["status"]), find_ref(s, "logs:*", "another operation"))
        return True, {"rev": last["rev"], "status": last["status"], "good": max((h["rev"] for h in s.helm if h["status"] in ("deployed", "superseded") and h["rev"] != last["rev"]), default=None)}, refs, ""
    return False, {}, [], "The newest Helm revision is not in a pending-* state."


def r_probe_refused(s):
    ref = [e for e in s.events if e["reason"] == "Unhealthy" and "connection refused" in e["msg"]]
    if ref:
        m = re.search(r":(\d+)\"?: connect", ref[0]["msg"]) or re.search(r":(\d+)/", ref[0]["msg"])
        pport = s.extra.get("probe_port") or (int(m.group(1)) if m else None)
        aport = s.extra.get("app_port")
        refs = _refs(find_ref(s, "events", "connection refused"), find_ref(s, "logs:*", "listening on"), find_ref(s, "pods", "0/1"))
        return True, {"probe_port": pport, "app_port": aport}, refs, ""
    return False, {}, [], "No readiness probe is failing with connection refused."


def r_probe_slow(s):
    slow = [e for e in s.events if e["reason"] == "Unhealthy" and re.search(r"deadline exceeded|timeout|Client.Timeout", e["msg"])]
    if slow:
        return True, {}, _refs(find_ref(s, "events", "Readiness")), ""
    return False, {}, [], "No probe failure is a timeout, so start-up time is not the cause."


def r_iam(s):
    for name, ln in _all_logs(s):
        if "AssumeRoleWithWebIdentity" in ln and re.search(r"AccessDenied|Not authorized", ln):
            exp, got = s.extra.get("sa_expected"), s.extra.get("trust_sub")
            refs = _refs(find_ref(s, "logs:*", "AssumeRoleWithWebIdentity"), find_ref(s, "iam", ":sub"), find_ref(s, "sa", "role-arn"))
            return True, {"expected": exp, "trusted": got, "mismatch": exp != got}, refs, ""
    return False, {}, [], "No log shows an AssumeRoleWithWebIdentity denial."


RULES = [
    Rule("missing-env", "Missing environment variable at start-up", "Config", r_missing_env,
         "Re-attach the config that provides {var} (env group / secret reference) and let the pods roll.",
         "{app} was crash-looping because the process needs the setting {var} at start-up and the new release no longer received it. We re-attached it from the secret, and the pods are healthy again.",
         "Going forward, re-attach an env group right after renaming it, and keep a required-settings check in the pipeline so a missing value fails the deploy instead of the running pods.",
         "kubectl get pods -n {ns}"),
    Rule("oom-killed", "Container killed for exceeding its memory limit", "Resources", r_oom,
         "Raise the memory limit above the working set the job really needs ({need}Mi observed), after checking node headroom.",
         "{app} was being killed by Kubernetes because the job needs about {need}Mi of memory and the container was capped at {limit}Mi, which is why the logs end abruptly with no error. We raised the limit with room to spare on the node.",
         "Going forward, set the memory limit from the observed peak plus about 25 percent, and watch the working-set graph against the limit for the largest partition.",
         "kubectl top pod -n {ns}"),
    Rule("image-not-found", "Image tag does not exist in the registry", "Registry", r_pull_notfound,
         "Roll back to the newest tag that exists ({tags_last}) and fix the CI push step for {tag}.",
         "The new release could not start because the image tag {tag} was never pushed to your registry, so Kubernetes had nothing to pull. Your credentials were fine. We pointed the app back at the last good tag so it is running again.",
         "Going forward, make the deploy step depend on a successful image push, or check the tag exists before rolling out.",
         "kubectl rollout status deploy/{app} -n {ns}"),
    Rule("image-auth", "Registry rejected the pull credentials", "Registry", r_pull_auth,
         "Refresh the registry pull secret and re-create the pods.",
         "The pods could not pull the image because the registry rejected the credentials.",
         "Going forward, rotate registry credentials through the platform so the pull secret updates with them.",
         "kubectl get pods -n {ns}"),
    Rule("pending-cpu-ceiling", "Pods unschedulable: node group is at its maximum", "Capacity", r_pending_cpu,
         "Raise the node group maximum so the autoscaler can add nodes (quota already has room), keeping CPU requests honest.",
         "{count} of the new pods could not be placed because no node had {cpu}m of CPU free and your node group was already at its maximum size of {node_max}, so the autoscaler was not allowed to add a node. We raised the maximum; the new nodes joined and the pods are running.",
         "Going forward, set the node group maximum with headroom above your highest planned replica count, and alert on pods Pending for more than a few minutes.",
         "kubectl get pods -n {ns}"),
    Rule("helm-pending", "Helm release locked in a pending state", "Helm", r_helm_pending,
         "Roll back to the last deployed revision ({good}) to release the lock, then re-run the deploy.",
         "Deploys were refused because revision {rev} of the release was left in {status} when the CI runner was cancelled mid-upgrade, and Helm blocks new operations while a release is pending. We rolled back to revision {good}, which clears the lock without touching your running pods.",
         "Going forward, avoid cancelling a CI job during helm upgrade, and use --atomic with a timeout so a failed upgrade rolls itself back.",
         "helm history {app} -n {ns}"),
    Rule("probe-port-mismatch", "Readiness probe checks a port the app is not listening on", "Probes", r_probe_refused,
         "Point the readiness probe at the port the app listens on ({app_port}), not {probe_port}.",
         "New pods never became Ready because the readiness probe checks port {probe_port} while the app listens on {app_port}, so Kubernetes kept them out of the load balancer and traffic was left to fewer healthy pods, which is what you saw as 502s. We corrected the probe port and the rollout completed.",
         "Going forward, derive the probe port and the container port from one setting so they cannot drift apart.",
         "kubectl rollout status deploy/{app} -n {ns}"),
    Rule("probe-slow-start", "Readiness probe times out during start-up", "Probes", r_probe_slow,
         "Increase initialDelaySeconds or add a startupProbe.",
         "The new pods failed their readiness probe by timing out during start-up.",
         "Going forward, add a startupProbe for slow-booting services.",
         "kubectl get pods -n {ns}"),
    Rule("irsa-trust-mismatch", "AWS role trust does not match the pod's service account", "Cloud IAM", r_iam,
         "Update the role's trust policy subject to {expected} (it currently trusts {trusted}).",
         "The job could not assume its AWS role because the role's trust policy only allows the service account {trusted}, while the job runs as {expected}. The role was copied from staging with the staging namespace in it. We updated the trust to the prod subject and the job ran.",
         "Going forward, generate the trust policy from the target namespace and service account instead of copying it between environments.",
         "kubectl get pods -n {ns}"),
    Rule("app-error", "Application exits with an error (exit 1)", "Application", r_generic_crash,
         "Read the stack trace in the previous container's logs; the platform layer looks healthy.",
         "The app is exiting with an error at start-up; we are reading the stack trace with you.",
         "Going forward, log a clear start-up error naming any missing setting.",
         "kubectl logs -n {ns}", generic=True),
]
BY_RULE = {r.id: r for r in RULES}


def triage(snap: Snapshot) -> dict:
    results = []
    matched_nongeneric = False
    for r in RULES:
        ok, facts, refs, note = r.check(snap)
        if r.generic and matched_nongeneric:
            ok, note = False, "Superseded: a more specific cause matched."
        if ok and not r.generic:
            matched_nongeneric = True
        sources = {ref["section"].split(":")[0] for ref in refs}
        conf = "high" if ok and len(sources) >= 2 else "medium" if ok else None
        results.append({"id": r.id, "title": r.title, "family": r.family, "matched": ok, "confidence": conf,
                        "facts": facts, "refs": refs, "ruled_out": note})
    results.sort(key=lambda x: (not x["matched"], x["confidence"] != "high"))
    top = next((x for x in results if x["matched"]), None)
    return {"findings": results, "top": top["id"] if top else None}


class _Fmt(dict):
    def __missing__(self, key):
        return "?"


def text_for(rule_id: str, field: str, snap: Snapshot, facts: dict) -> str:
    r = BY_RULE[rule_id]
    f = _Fmt({"ns": snap.ns, "app": snap.app, **facts})
    if "tags" in facts:
        f["tags_last"] = facts["tags"][-1] if facts["tags"] else "?"
    return getattr(r, field).format_map(f)
