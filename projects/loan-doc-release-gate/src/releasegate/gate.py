"""Document comparison and the promotion rules. Stateless: the caller holds the state."""

import datetime as dt
import hashlib

from . import data


def compare(release_id):
    """One finding per changed document field, grouped across the sample loans."""
    release = data.RELEASES[release_id]
    found = {}
    for loan in data.LOANS:
        before, after = data.render(loan), data.render(loan, release_id)
        for doc in before:
            for field in sorted(set(before[doc]) | set(after[doc])):
                old, new = before[doc].get(field), after[doc].get(field)
                if old != new:
                    found.setdefault((doc, field), []).append({"loan": loan["id"], "before": old, "after": new})
    out = []
    for (doc, field), loans in found.items():
        tickets = [t["key"] for t in release["tickets"] if (t["doc"], t["field"]) == (doc, field)]
        out.append({"id": hashlib.sha1(f"{release_id}|{doc}|{field}".encode()).hexdigest()[:8], "doc": doc,
                    "field": field, "ticket": tickets[0] if tickets else None, "loans": loans})
    return sorted(out, key=lambda f: (f["ticket"] is not None, f["doc"], f["field"]))


def approvers(release_id):
    extra = ["Compliance"] if any(f["doc"] == "Closing Disclosure" for f in compare(release_id)) else []
    return data.APPROVERS + extra


def blackout(date):
    day = dt.date.fromisoformat(date)
    for b in data.BLACKOUTS:
        if dt.date.fromisoformat(b["start"]) <= day <= dt.date.fromisoformat(b["end"]):
            return b
    return None


def conflicts(release_id):
    mine = data.RELEASES[release_id]
    out = []
    for other_id, other in data.RELEASES.items():
        if other_id == release_id:
            continue
        shared = sorted(set(mine["files"]) & set(other["files"]))
        if shared:
            out.append(f"{release_id} and {other_id} both change {', '.join(shared)}")
    return out


def blockers(state, target):
    """Why `state["release"]` may not be promoted to `target`. An empty list means go."""
    rid = state["release"]
    release = data.RELEASES[rid]
    done = state.get("promoted", [])
    hotfix = (state.get("hotfix_reason") or "").strip()
    out = []
    if target in done:
        return [f"{rid} is already in {target}"]
    previous = {"Stage": "QA", "Production": "Stage", "Partner sandbox": "Production", "Customer UAT": "Production"}.get(target)
    if previous and previous not in done:
        out.append(f"Promote to {previous} first")
    if target in ("Production", *data.EXTENDED):
        decisions = state.get("decisions", {})
        for f in compare(rid):
            d = decisions.get(f["id"], {})
            where = f"{f['doc']}: {f['field']}"
            if d.get("verdict") not in ("approved", "rejected") or not (d.get("by") or "").strip():
                out.append(f"Document difference not decided: {where}")
            elif d["verdict"] == "rejected":
                out.append(f"Document difference rejected, fix and rebuild: {where}")
        approvals = state.get("approvals", {})
        out += [f"Approval missing: {role}" for role in approvers(rid) if not (approvals.get(role) or "").strip()]
        out += [f"{t['key']} is {t['status']}: {t['summary']}" for t in release["tickets"] + release["it"] if t["status"] != "Done"]
        for service, version in release["needs"].items():
            if data.PRODUCTION.get(service) != version:
                out.append(f"Dependency: Production needs {service} {version} first")
    if target == "Production":
        date = state.get("date") or release["date"]
        frozen = blackout(date)
        if frozen and not hotfix:
            out.append(f"Blackout on {date}: {frozen['why']}")
        if frozen and hotfix and not (state.get("approvals", {}).get("IT director") or "").strip():
            out.append("Approval missing: IT director (hotfix during a blackout)")
        if not state.get("rollback_tested"):
            out.append("Rollback not rehearsed")
    return out


def promote(state, target):
    if target not in data.ENVS:
        raise ValueError(f"unknown environment: {target}")
    why = blockers(state, target)
    promoted = state.get("promoted", []) if why else state.get("promoted", []) + [target]
    return {"ok": not why, "blockers": why, "promoted": promoted}


def environments(state):
    """Versions per environment and which ones have drifted from production."""
    release = data.RELEASES[state["release"]]
    done = state.get("promoted", [])
    new = release["versions"]
    rolled = state.get("rolled_back", False)
    prod = dict(data.PRODUCTION, **(new if "Production" in done and not rolled else {}))
    envs = {"Production": prod}
    for name in data.ENVS:
        if name == "Production":
            continue
        base = data.PARITY.get(name, data.PRODUCTION)
        if name in state.get("synced", []):
            base = prod
        ahead = name in done and not (rolled and name in data.EXTENDED and name in state.get("synced", []))
        envs[name] = dict(base, **(new if ahead else {}))
    drift = {n: sorted(s for s, v in envs[n].items() if v != prod[s] and (rolled or n not in done)) for n in data.EXTENDED}
    return {"envs": {n: envs[n] for n in data.ENVS}, "drift": {n: d for n, d in drift.items() if d}}


def runbook(state):
    rid = state["release"]
    release = data.RELEASES[rid]
    decisions = state.get("decisions", {})
    versions = ", ".join(f"{s} {v}" for s, v in release["versions"].items())
    back = ", ".join(f"{s} {data.PRODUCTION[s]}" for s in release["versions"])
    lines = [f"# Runbook {rid}: {release['title']}", "", f"Planned date: {state.get('date') or release['date']}",
             f"Deploy: {versions}", f"Roll back to: {back} (revert the image tag in Git, Argo CD syncs it)", ""]
    if (state.get("hotfix_reason") or "").strip():
        lines += [f"Hotfix, off cycle. Reason: {state['hotfix_reason'].strip()}", ""]
    lines += ["## Document differences"]
    for f in compare(rid):
        d = decisions.get(f["id"], {})
        verdict = f"{d['verdict']} by {d['by']}" if d.get("verdict") and d.get("by") else "not decided"
        lines.append(f"- {f['doc']}: {f['field']} ({f['ticket'] or 'no ticket'}): {verdict}")
    lines += ["", "## Approvals"]
    lines += [f"- {r}: {state.get('approvals', {}).get(r) or 'missing'}" for r in approvers(rid)]
    lines += ["", "## Open before Production"]
    open_now = blockers(dict(state, promoted=["QA", "Stage"]), "Production")
    lines += [f"- {b}" for b in open_now] or ["- nothing"]
    return "\n".join(lines) + "\n"
