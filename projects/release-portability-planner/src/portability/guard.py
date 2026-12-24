"""The checks a behaviour-changing patch must pass, whoever wrote it."""
from .checks import Finding, check, claim_users, containers, ref, security_gaps
from .fixes import MAX_OPS, BadPatch, apply, switches
from .load import Site, pod_spec

NAMES = ["Applies cleanly", "Clears this problem", "Causes no new problem", "Keeps stored data", "No weaker security",
         "Same software", "Keeps the workload running", "Stays with this problem"]


def _env(doc) -> dict:
    return {(c["name"], e["name"]): {k: v for k, v in e.items() if k != "name"}
            for c, _ in containers(doc) for e in c.get("env", [])}


def _value(doc, name):
    return next((v.get("value") for (_, n), v in _env(doc).items() if n == name), None)


def _mounted(doc) -> set[str]:
    """Claims that a container of this workload really mounts."""
    used = {m["name"] for c, _ in containers(doc) for m in c.get("volumeMounts", [])}
    out = {v["persistentVolumeClaim"].get("claimName") for v in pod_spec(doc).get("volumes", [])
           if "persistentVolumeClaim" in v and v["name"] in used}
    return out | {c["metadata"]["name"] for c in doc["spec"].get("volumeClaimTemplates", []) if c["metadata"]["name"] in used}


def _data(before, after, docs_after, deleted) -> str:
    lost = _mounted(before) - _mounted(after)
    store = switches(before)["store"]
    if lost and not (store and _value(after, store[0]) == store[1] and _value(after, store[2])):
        switch = f" The release offers {store[0]}={store[1]} with {store[2]} for this." if store else ""
        return f"{', '.join(sorted(lost))} is no longer mounted, so its files are lost on a restart.{switch}"
    still = [n for n in deleted if claim_users(docs_after, n)]
    return f"{still[0]} is deleted but still in use." if still else ""


def _security(before, after) -> str:
    worse = security_gaps(after, "restricted") - security_gaps(before, "restricted")
    if pod_spec(before).get("serviceAccountName") != pod_spec(after).get("serviceAccountName"):
        worse.add("the service account changes")
    return "; ".join(sorted(worse))


def _software(before, after) -> str:
    def what(d):
        return {c["name"]: tuple(str(c.get(k)) for k in ("image", "command", "args")) for c, _ in containers(d)}
    a, b = what(before), what(after)
    changed = sorted(n for n in a.keys() | b.keys() if a.get(n) != b.get(n))
    return f"Container {', '.join(changed)} is added, removed or runs another image or command." if changed else ""


def _running(before, after) -> str:
    a, b = before["spec"].get("replicas", 1), after["spec"].get("replicas", 1)
    if b < a:
        return f"Replicas fall from {a} to {b}."
    if after["spec"].get("suspend") and not before["spec"].get("suspend"):
        return "The job is suspended."
    has = switches(before)
    gone = {n for _, n in _env(before).keys() - _env(after).keys()}
    for name in sorted(gone):
        if name in has["optional"]:
            continue
        off = has["off"]
        if not (off and off[2] == name and _value(after, off[0]) == off[1]):
            need = f" It can go only with {off[0]}={off[1]}." if off and off[2] == name else ""
            return f"{name} is removed, but the release does not say it can run without it.{need}"
    return ""


def _scope(before, after, patches, f: Finding) -> str:
    claim = f"PersistentVolumeClaim/{f.subject}" if f.kind == "shared" else None
    for p in patches:
        name = f"{p['target'].get('kind')}/{p['target'].get('name')}"
        if name not in (f.resource, claim):
            return f"It also changes {name}."
        if p.get("delete") and name != claim:
            return f"It deletes {name}."
    has = switches(before)
    allowed = {f.subject, *(has["off"] or ()), *(has["store"] or ())}
    a, b = _env(before), _env(after)
    other = sorted({n for c, n in a.keys() | b.keys() if a.get((c, n)) != b.get((c, n))} - allowed)
    return f"It also changes the setting {', '.join(other)}." if other else ""


def judge(docs: list[dict], site: Site, f: Finding, patches) -> dict:
    says = dict.fromkeys(NAMES, "")
    try:
        after_docs = apply(docs, patches, MAX_OPS)
        found = check(after_docs, site)
        before = next(d for d in docs if ref(d) == f.resource)
        after = next((d for d in after_docs if ref(d) == f.resource), None)
        if after is None:
            raise BadPatch(f"It deletes {f.resource}.")
    except (BadPatch, AttributeError, TypeError, KeyError, IndexError) as exc:
        says["Applies cleanly"] = str(exc) if isinstance(exc, BadPatch) else "Afterwards the resource cannot be read."
        return {"ok": False, "checks": [{"name": NAMES[0], "ok": False, "says": says[NAMES[0]]}]}
    known = {x.key for x in check(docs, site)}
    same = next((x for x in found if x.key == f.key), None)
    new = [x for x in found if x.key not in known]
    says["Clears this problem"] = same.says if same else ""
    says["Causes no new problem"] = " ".join(x.says for x in new)
    deleted = [p["target"]["name"] for p in patches if p.get("delete")]
    says["Keeps stored data"] = _data(before, after, after_docs, deleted)
    says["No weaker security"] = _security(before, after)
    says["Same software"] = _software(before, after)
    says["Keeps the workload running"] = _running(before, after)
    says["Stays with this problem"] = _scope(before, after, patches, f)
    return {"ok": not any(says.values()), "checks": [{"name": n, "ok": not s, "says": s} for n, s in says.items()]}
