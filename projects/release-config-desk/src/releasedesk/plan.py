"""Compare two environments for a promotion and say what stops it, what to watch and how to run it."""

from datetime import time

from . import data

OPEN, CLOSE = time(9, 30), time(16, 0)
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
PAIRS = {"QA": "Staging", "Staging": "Production"}


def version_tuple(v):
    return tuple(int(x) for x in v.split("."))


def versions(env):
    i = data.ENVS.index(env)
    return {c: v[i] for c, v in data.VERSIONS.items()}


def proposed_value(opt, source, target):
    if opt["scope"] == "environment":
        return opt["values"][target]
    return opt["values"][source]


def parse(opt, raw):
    if raw is None or str(raw).strip() == "":
        return None
    text = str(raw).strip()
    if opt["kind"] == "int":
        digits = text.replace(",", "").replace("_", "")
        if not digits.isdecimal() or len(digits) > 12:
            raise ValueError("use a whole number")
        return int(digits)
    if opt["kind"] == "bool":
        if text.lower() not in ("true", "false"):
            raise ValueError("use true or false")
        return text.lower() == "true"
    if len(text) > 80 or not all(c.isalnum() or c in ".:-_," for c in text):
        raise ValueError("letters, digits and . : - _ , only, at most 80")
    return text


def is_looser(opt, old, new):
    if old is None or new is None or old == new:
        return False
    if opt["looser"] == "higher":
        return new > old
    if opt["looser"] == "false":
        return old and not new
    return False


def build(source, day="Thursday", clock="10:30", overrides=None, upgrades=None, approved=()):
    target = PAIRS[source]
    overrides, upgrades = overrides or {}, upgrades or {}
    src, tgt = versions(source), versions(target)
    for comp, ver in upgrades.items():
        if ver not in data.AVAILABLE.get(comp, []):
            raise ValueError(f"{comp}: version {ver} is not available")
        src[comp] = ver
    findings, rows = [], []

    def find(level, key, text, fix):
        findings.append({"level": level, "key": key, "text": text, "fix": fix})

    for comp, ver in src.items():
        for other, minimum in data.NEEDS.get(comp, {}).get(ver, {}).items():
            if version_tuple(src[other]) < version_tuple(minimum):
                find("block", other, f"{comp} {ver} needs {other} {minimum} or newer; this release has {src[other]}.",
                     f"Add {other} {minimum} to the release.")

    for opt in data.OPTIONS:
        comp, key = opt["component"], opt["key"]
        ident = f"{comp}.{key}"
        old = opt["values"][target]
        new = proposed_value(opt, source, target)
        if ident in overrides:
            try:
                new = parse(opt, overrides[ident])
            except ValueError as e:
                raise ValueError(f"{ident}: {e}") from None
        exists = not opt["since"] or version_tuple(src[comp]) >= version_tuple(opt["since"])
        if not exists:
            continue
        if new is None:
            find("block", ident, f"{ident} has no value for {target}. {opt['impact']}", "Give it a value below.")
        elif opt["kind"] == "int" and not opt["low"] <= new <= opt["high"]:
            find("block", ident, f"{ident} = {new} is outside {opt['low']} to {opt['high']}.",
                 "Set a value inside the range.")
        if opt["scope"] == "environment":
            others = [v for e, v in opt["values"].items() if e != target]
            if new in others:
                find("block", ident, f"{ident} = {new} belongs to another environment, not {target}.",
                     f"Keep the {target} value.")
        if is_looser(opt, old, new) and ident not in approved:
            find("block", ident, f"{ident} loosens a limit: {old} to {new}. {opt['impact']}",
                 "A second person approves it, or keep the old value.")
        changed = new != old
        rows.append({"id": ident, "component": comp, "key": key, "old": old, "new": new, "changed": changed,
                     "scope": opt["scope"], "impact": opt["impact"], "restart": opt["restart"],
                     "looser": is_looser(opt, old, new), "approved": ident in approved})

    bumps = [{"component": c, "old": tgt[c], "new": src[c]} for c in src if src[c] != tgt[c]]
    restarts = sorted({b["component"] for b in bumps} | {r["component"] for r in rows if r["changed"] and r["restart"]})
    hour, minute = (int(x) for x in clock.split(":"))
    in_session = day in DAYS[:5] and OPEN <= time(hour, minute) < CLOSE
    if target == "Production" and restarts and in_session:
        find("block", "window", f"{day} {clock} Eastern is inside trading hours (09:30 to 16:00) and "
             f"these restart: {', '.join(restarts)}.", "Plan it before 09:30, after 16:00 or on a weekend.")
    if not bumps and not any(r["changed"] for r in rows):
        find("note", "empty", f"{source} and {target} already match.", "Nothing to deploy.")

    blocks = sum(f["level"] == "block" for f in findings)
    result = {"source": source, "target": target, "day": day, "clock": clock, "ready": blocks == 0, "blocks": blocks,
              "findings": findings, "versions": bumps, "options": rows, "restarts": restarts}
    result["documents"] = documents(result, src) if blocks == 0 else {}
    return result


def yaml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v) if isinstance(v, int) else f'"{v}"'


def shown(v):
    return "not set" if v is None else v


def documents(plan, release):
    target = plan["target"]
    lines = [f"# group_vars/{target.lower()}.yml", "component_versions:"]
    lines += [f"  {c}: \"{v}\"" for c, v in release.items()]
    lines.append("component_config:")
    for comp in release:
        lines.append(f"  {comp}:")
        lines += [f"    {r['key']}: {yaml_value(r['new'])}" for r in plan["options"] if r["component"] == comp]

    notes = [f"# Release notes: {plan['source']} to {target}", f"Planned: {plan['day']} {plan['clock']} Eastern", "",
             "## Versions"]
    notes += [f"- {b['component']}: {b['old']} -> {b['new']}" for b in plan["versions"]] or ["- unchanged"]
    notes += ["", "## Configuration"]
    changed = [r for r in plan["options"] if r["changed"]]
    notes += [f"- {r['id']}: {shown(r['old'])} -> {r['new']}{' (approved by a second person)' if r['approved'] else ''}. "
              f"{r['impact']}" for r in changed] or ["- unchanged"]

    steps = ["# Runbook", f"1. Record the current {target} versions and config (the rollback point).",
             "2. Jenkins: build once, promote the same image digests; do not rebuild.",
             f"3. Ansible: apply group_vars/{target.lower()}.yml with --check --diff first, then without."]
    order = [c for c in ("risk-service", "pricing-engine", "order-gateway", "admin-console") if c in plan["restarts"]]
    steps += [f"{n}. Restart {c}; wait for its health check before the next one." for n, c in enumerate(order, 4)]
    steps.append(f"{len(order) + 4}. Any check fails: put the recorded versions and config back, restart in the same order.")
    unset = [r["id"] for r in changed if r["old"] is None]
    if unset:
        steps[-1] += f" Remove {', '.join(unset)} (not set before this release); do not give it a value."

    sql = ["-- MariaDB, version and configuration map. Generated for review; this demo does not run it.",
           "-- record_release() is a stored procedure the real database would provide."]
    sql += [f"CALL record_release('{target}', '{c}', '{v}');" for c, v in release.items()]
    return {"Release notes": "\n".join(notes), "Ansible variables": "\n".join(lines), "Runbook": "\n".join(steps),
            "Version map SQL": "\n".join(sql)}
