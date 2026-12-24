"""Edits the files in place, so that each way out is checked by the same rules as the request."""

from __future__ import annotations

import copy
import difflib
import re
from dataclasses import dataclass, field
from importlib import resources as package_files

import yaml

from . import artefacts as a
from .budget import BUSY_TARGET, Load, check, pick, pooled, up

Files = dict[str, str]


def sample() -> Files:
    root = package_files.files("surgecheck") / "sample"
    return {key: (root / name).read_text() for key, name in a.NAMES.items()}


def edit_docs(text: str, wanted, mutate, substitute) -> str:
    """Changes matching YAML documents. The text edit is kept only when it parses to exactly the wanted object;
    otherwise the document is written out again, which loses its comments."""
    parts = re.split(r"(?m)^(---[^\n]*\n?)", text)
    for i, part in enumerate(parts):
        if part.startswith("---") or not part.strip():
            continue
        doc = yaml.load(part, Loader=a.LOADER)
        if not isinstance(doc, dict):
            continue
        target = copy.deepcopy(doc)
        items = target.get("items") if str(doc.get("kind", "")).endswith("List") else [target]
        hits = [d for d in items or [] if isinstance(d, dict) and wanted(d)]
        if not hits:
            continue
        for d in hits:
            mutate(d)
        if target == doc:
            continue
        edited = substitute(part)
        parts[i] = edited if yaml.load(edited, Loader=a.LOADER) == target else yaml.safe_dump(target, sort_keys=False)
    return "".join(parts)


def site_of(files: Files, name: str) -> a.Site:
    return pick(a.read_sites(files["sites"])[0], name)


def set_max_replicas(files: Files, name: str, pods: int) -> Files:
    site = site_of(files, name)
    plain = site.name.split("/")[-1]

    def scaler(d):
        return (
            d.get("kind") == "HorizontalPodAutoscaler"
            and a.ident(d)[0] == site.namespace
            and a.dig(d, "spec", "scaleTargetRef", "name") == plain
        )

    if any(scaler(d) for d in a.load_docs(files["sites"])):
        wanted, key = scaler, "maxReplicas"
    else:
        wanted, key = lambda d: d.get("kind") == "Deployment" and a.ident(d) == (site.namespace, plain), "replicas"

    def mutate(d):
        d["spec"][key] = pods
        if key == "maxReplicas" and int(d["spec"].get("minReplicas") or 1) > pods:
            d["spec"]["minReplicas"] = pods

    text = edit_docs(files["sites"], wanted, mutate, lambda t: re.sub(rf"\b{key}:\s*\d+", f"{key}: {pods}", t, count=1))
    return {**files, "sites": text}


def route_through_pooler(files: Files, name: str, load: Load) -> Files:
    sites, pods = a.read_sites(files["sites"])
    site = pick(sites, name)
    pooler = a.read_pooler(files["pgbouncer"], pods)
    existing = pooler.databases.get(site.db_name)
    mode = existing.mode if existing else pooler.session_mode_default
    held = load.page_ms if mode == "session" else load.database_ms
    size = max(1, up(up(load.pages_per_second * held / 1000 / BUSY_TARGET) / pooler.pods))
    host = site.db_host.split(":")[0]
    if pooled(site.db_host):
        host = existing.host if existing else pooler.pool(site.db_name).host

    line = f"{site.db_name} = host={host} port=5432 dbname={site.db_name} pool_size={size}"
    ini = files["pgbouncer"]
    old = re.search(rf"(?m)^{re.escape(site.db_name)}\s*=.*$", ini)
    if old:
        body = re.sub(r"\s*\bpool_size\s*=\s*\d+", "", old[0]) + f" pool_size={size}"
        ini = ini[: old.start()] + body + ini[old.end() :]
    elif re.search(r"(?m)^\[databases\][^\n]*\n", ini):
        ini = re.sub(r"(?m)^\[databases\][^\n]*\n(?:[ \t]*[^\s\[;#][^\n]*\n)*", lambda m: m[0] + line + "\n", ini, count=1)
    else:
        ini = f"[databases]\n{line}\n\n{ini}"

    target = next((s.db_host for s in sites if pooled(s.db_host)), f"pgbouncer.{site.namespace}.svc")

    def wanted(d):
        if d.get("kind") not in ("Deployment", "CronJob") or a.ident(d)[0] != site.namespace:
            return False
        return any(e.get("name") == "DB_NAME" and str(e.get("value")) == site.db_name for e in env_items(d))

    def mutate(d):
        for item in env_items(d):
            if item.get("name") == "DB_HOST" and "value" in item:
                item["value"] = target

    text = edit_docs(
        files["sites"], wanted, mutate,
        lambda t: re.sub(r"(name:\s*DB_HOST\s*\n\s*value:\s*)\S+", lambda m: m[1] + target, t),
    )  # fmt: skip
    if not pooled(pick(a.read_sites(text)[0], name).db_host):
        raise a.InputError("DB_HOST comes from a ConfigMap in this file. Write it as a plain value to use this option.")
    return {**files, "sites": text, "pgbouncer": ini}


def env_items(d: dict) -> list[dict]:
    spec = a.dig(d, "spec", default={})
    if d.get("kind") == "CronJob":
        spec = a.dig(spec, "jobTemplate", "spec", default={})
    found = []
    for container in a.dig(spec, "template", "spec", "containers", default=[]):
        found += [e for e in a.dig(container, "env", default=[]) if isinstance(e, dict)]
    return found


def fix_site_settings(files: Files) -> Files:
    text = files["config"]
    cfg = a.read_config(text)
    if not text.strip():
        text = "<?php\n"

    def put(text: str, key: str, value: str, new_line: str) -> str:
        found = a.last_setting(text, key)
        if found:
            return text[: found.start(1)] + value + text[found.end(1) :]
        before = re.search(r"(?m)^\s*require_once", a.mask_comments(text))
        at = before.start() if before else len(text)
        return text[:at] + ("" if text[:at].endswith("\n") else "\n") + new_line + "\n" + text[at:]

    lock = cfg.lock_factory
    if lock is None or "postgres_lock" in lock or "auto" in lock:
        value = "'\\core\\lock\\db_record_lock_factory'"
        text = put(text, "lock_factory", value, f"$CFG->lock_factory = {value};")
    if cfg.fetch_buffer:
        text = put(text, "fetchbuffersize", "0", "$CFG->dboptions['fetchbuffersize'] = 0;")
    if cfg.session_handler and "database" in cfg.session_handler:
        text = put(text, "session_handler", "'\\core\\session\\redis'", "")
    return {**files, "config": text}


# --- Terraform text edits


def block_span(text: str, kind: str, name: str) -> tuple[int, int] | None:
    head = re.search(rf'resource\s+"{kind}"\s+"{re.escape(name)}"\s*\{{', text)
    if not head:
        return None
    depth, at = 1, head.end()
    while at < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[at], 0)
        at += 1
    return head.end(), at - 1


def instance_label(text: str, identifier: str) -> tuple[str, dict, dict]:
    found = a.resources(text)
    groups = found.get("aws_db_parameter_group", {})
    for label, inst in found.get("aws_db_instance", {}).items():
        if str(inst.get("identifier", label)) == identifier:
            return label, inst, groups
    raise a.InputError(f"database.tf has no aws_db_instance with the identifier {identifier}.")


def set_parameter(files: Files, identifier: str, name: str, value: int) -> Files:
    text = files["database"]
    _, inst, groups = instance_label(text, identifier)
    span = block_span(text, "aws_db_parameter_group", a.group_name(inst, groups) or "")
    if not span:
        raise a.InputError("database.tf does not contain the parameter group of this server.")
    body = text[span[0] : span[1]]
    pattern = rf'(parameter\s*\{{[^}}]*?name\s*=\s*"{re.escape(name)}"[^}}]*?value\s*=\s*)("[^"]*"|\S+)'
    new, count = re.subn(pattern, lambda m: f'{m[1]}"{value}"', body, count=1)
    if not count:
        new = body.rstrip() + (
            f'\n\n  parameter {{\n    name         = "{name}"\n    value        = "{value}"\n'
            '    apply_method = "pending-reboot"\n  }\n'
        )
    return {**files, "database": text[: span[0]] + new + text[span[1] :]}


def set_instance_class(files: Files, identifier: str, value: str) -> Files:
    text = files["database"]
    label, _, _ = instance_label(text, identifier)
    span = block_span(text, "aws_db_instance", label)
    body = re.sub(r'(instance_class\s*=\s*)"[^"]*"', lambda m: f'{m[1]}"{value}"', text[span[0] : span[1]], count=1)
    return {**files, "database": text[: span[0]] + body + text[span[1] :]}


# --- The ways out


@dataclass
class Option:
    id: str
    title: str
    change: str = ""
    cost: str = ""
    available: bool = True
    why_not: str = ""
    verdict: str = ""
    blocked_by: list[str] = field(default_factory=list)
    outcome: str = ""
    learners_carried: int = 0
    connections: int = 0
    max_replicas: int | None = None
    max_connections: int | None = None
    instance_class: str | None = None


def largest_fit(files: Files, name: str, load: Load) -> int | None:
    base = check(files, name, load)
    fits = [
        p for p in range(1, base.site.pods_max + 1)
        if base.site.rollout(p) < (base.first_refused_pod or 10**9)
    ]  # fmt: skip
    return max(fits, default=None)


def raised(files: Files, name: str, load: Load) -> tuple[Files, int, str]:
    r = check(files, name, load)
    need = r.total + r.server.reserved
    files = set_parameter(files, r.server.identifier, "max_connections", need)
    size = r.server.instance_class
    while any(f.code == "memory" for f in check(files, name, load).findings):
        size = a.larger(size)
        if not size:
            raise a.InputError(f"No larger instance in this family has the memory for {need} connections.")
        files = set_instance_class(files, r.server.identifier, size)
    return files, need, size


def apply(files: Files, option: str, name: str, load: Load) -> Files:
    if option == "cap":
        pods = largest_fit(files, name, load)
        if pods is None:
            raise a.InputError("Not even one pod of this site fits next to the other sites.")
        return set_max_replicas(files, name, pods)
    if option == "raise":
        return raised(files, name, load)[0]
    if option == "pool":
        return route_through_pooler(files, name, load)
    if option == "site_settings":
        return fix_site_settings(files)
    raise a.InputError(f"There is no option called {option[:40]!r}.")


def options(files: Files, name: str, load: Load) -> list[Option]:
    now = check(files, name, load)
    fits = now.total <= now.usable
    sites_on_server = len(now.neighbours) + 1

    cap = Option("cap", "Allow fewer pods")
    if fits:
        cap.available, cap.why_not = False, "Not needed: the connections already fit."
    else:
        cap.max_replicas = largest_fit(files, name, load)
        if cap.max_replicas is None:
            cap.available, cap.why_not = False, "Not even one pod fits next to the other sites."
        else:
            cap.change = f"maxReplicas {cap.max_replicas} instead of {now.site.pods_max}"
            cap.cost = "One line, no restart. The site gets less room."

    pool = Option("pool", "Route the site through PgBouncer")
    mode = now.pool.mode if now.pool else a.read_pooler(files["pgbouncer"], 1).session_mode_default
    pool.change = f"DB_HOST, and a pool in pgbouncer.ini with pool_mode = {mode}"
    pool.cost = "No database restart. The site must stop using locks and cursors that need one session."
    if now.pool and not any(f.code == "pool_queue" for f in now.findings) and not pooled_total_too_high(now):
        pool.available, pool.why_not = False, "In place."

    more = Option("raise", "Raise max_connections")
    if fits:
        more.available, more.why_not = False, "Not needed: the connections already fit."

    for opt in (cap, pool, more):
        if not opt.available:
            continue
        try:
            if opt.id == "raise":
                changed, opt.max_connections, opt.instance_class = raised(files, name, load)
                opt.change = f"max_connections {opt.max_connections}"
                bigger = opt.instance_class != now.server.instance_class
                opt.change += f", instance {opt.instance_class}" if bigger else ""
                opt.cost = f"The database restarts for all {sites_on_server} sites." + (
                    " The instance grows and costs more every month." if bigger else ""
                )
            else:
                changed = apply(files, opt.id, name, load)
            if opt.id == "pool":
                changed = fix_site_settings(changed)
        except a.InputError as exc:
            opt.available, opt.why_not = False, str(exc)
            continue
        after = check(changed, name, load)
        opt.verdict = after.verdict
        opt.blocked_by = [f.code for f in after.findings if f.blocks]
        opt.learners_carried = after.learners_carried
        opt.connections = after.total
        blocks = [f.title for f in after.findings if f.blocks]
        opt.outcome = f"{after.total} of {after.usable} connections, room for {after.learners_carried:,} learners. "
        opt.outcome += "Go." if not blocks else "Hold: " + "; ".join(b[0].lower() + b[1:] for b in blocks) + "."
    return [cap, pool, more]


def pooled_total_too_high(now) -> bool:
    return now.total > now.usable


def recommend(found: list[Option]) -> Option | None:
    """Smallest change first: one line, then no restart, then a restart for every site."""
    return next((o for o in found if o.available and o.verdict == "go"), None)


def hunks(old: list[str], new: list[str]) -> list[str]:
    """A unified diff made document by document: difflib treats lines repeated in every manifest as noise and would
    otherwise report half the file as changed."""

    def chunks(lines):
        cuts = [i for i, line in enumerate(lines) if line.startswith("---")] + [len(lines)]
        return [lines[a:b] for a, b in zip([0, *cuts], cuts, strict=False)]

    a_parts, b_parts = chunks(old), chunks(new)
    if len(a_parts) != len(b_parts):
        a_parts, b_parts = [old], [new]
    codes, at_a, at_b = [], 0, 0
    for left, right in zip(a_parts, b_parts, strict=True):
        part = (
            [("equal", 0, len(left), 0, len(right))]
            if left == right
            else difflib.SequenceMatcher(None, left, right, autojunk=False).get_opcodes()
        )
        for tag, i1, i2, j1, j2 in part:
            here = (tag, at_a + i1, at_a + i2, at_b + j1, at_b + j2)
            if codes and codes[-1][0] == tag == "equal":
                here = ("equal", codes[-1][1], here[2], codes[-1][3], here[4])
                codes.pop()
            codes.append(here)
        at_a, at_b = at_a + len(left), at_b + len(right)

    matcher = difflib.SequenceMatcher(None, [], [])
    matcher.opcodes = codes
    out = []
    for group in matcher.get_grouped_opcodes(3):
        a0, a1, b0, b1 = group[0][1], group[-1][2], group[0][3], group[-1][4]
        out.append(f"@@ -{a0 + (a1 > a0)},{a1 - a0} +{b0 + (b1 > b0)},{b1 - b0} @@")
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                out += [" " + line for line in old[i1:i2]]
            else:
                out += ["-" + line for line in old[i1:i2]] + ["+" + line for line in new[j1:j2]]
    return out


def diff(before: Files, after: Files) -> str:
    out = []
    for key, name in a.NAMES.items():
        old, new = before.get(key, ""), after.get(key, "")
        if old != new:
            out += [f"--- a/{name}", f"+++ b/{name}", *hunks(old.splitlines(), new.splitlines())]
    return "\n".join(out) + ("\n" if out else "")
