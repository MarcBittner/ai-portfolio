"""Turn figures and Ansible results into the sentences the page shows. Every number is counted here."""

import os
from pathlib import Path

from . import host, world

NUMBERS = {1: "One copy", 2: "Two copies", 3: "Three copies"}
STEPS = {"server_facts": "reading", "set_fact": "choosing", "lineinfile": "writing the name",
         "stop_copy": "stopping", "compare_records": "comparing records", "file": "removing the data folder",
         "check_answers": "checking the answers"}


def label(server):
    return server.replace("-", " ")


def plural(count, word):
    return f"{count:,} {word}{'' if count == 1 else 's'}"


def ranges(blocks):
    """[1,2,3,7] -> 'blocks 1 to 3 and 7'."""
    runs = []
    for block in sorted(blocks):
        if runs and block == runs[-1][1] + 1:
            runs[-1][1] = block
        else:
            runs.append([block, block])
    words = [f"{a:,}" if a == b else f"{a:,} to {b:,}" for a, b in runs]
    text = words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]
    return ("block " if len(blocks) == 1 else "blocks ") + text


def row(server_set, name):
    folder = server_set.server(name)
    running = host.programs(folder)
    indexers = [p for p in running if p["service"] == "indexer"]
    memory, disk = host.memory(folder, running), host.disk(folder)
    networks = sorted({p["network"] for p in indexers})
    programs = plural(len(indexers), "indexer")
    if len(networks) > 1:
        programs += f" ({' and '.join(networks)} network)"
    if any(p["service"] == "log-shipper" for p in running):
        programs += " + 1 log program"
    status = "short" if memory["low"] or disk["low"] else "ok"
    note = ""
    if name in server_set.kept:
        status = "kept"
        note = f"Folder kept: {plural(len(server_set.kept[name]), 'record')} only there"
    return {"server": label(name), "memory": memory, "disk": disk, "programs": programs,
            "status": status, "note": note}


def rows(server_set):
    return [row(server_set, name) for name in world.SERVERS]


def figures(server_set, name="server-3"):
    """The plain figures in the order a person reads them: memory, largest programs, largest folders."""
    folder = server_set.server(name)
    seen = host.facts(folder)
    copies = seen["copies"]
    largest = [{"mb": round(p["rss_kb"] / 1024, 1), "pid": p["pid"], "age_s": p["age_s"],
                "program": p["service"], "project": p["project"],
                "asked": p["asked_lately"] if p["service"] == "indexer" else None}
               for p in sorted(copies, key=lambda p: -p["rss_kb"])]
    paths = [Path(f["path"]) for f in seen["data"]] + [Path(f["file"]).parent for f in seen["folders"]]
    folders = sorted(({"kb": host.du_kb(p), "path": os.path.relpath(p, folder)} for p in paths),
                     key=lambda f: -f["kb"])
    indexers = [p for p in copies if p["service"] == "indexer"]
    cause, why = "", ""
    if len(indexers) > 1 and len({p["network"] for p in indexers}) == 1:
        asked = [p for p in indexers if p["asked_lately"]]
        which = ""
        if len(asked) == 1:
            order = "later" if asked[0]["started"] == max(p["started"] for p in indexers) else "first"
            which = f" Apps ask only the one started {order}."
        cause = (f"{NUMBERS.get(len(indexers), len(indexers))} of one indexer run on {label(name)}, both on the "
                 f"{indexers[0]['network']} network, each with its own memory and its own data.{which}")
        current = {f["project"] for f in seen["folders"]}
        gone = [p["project"] for p in indexers if p["project"] not in current]
        here = [f for f in seen["folders"] if f["project"] in {p["project"] for p in indexers}]
        if gone and here:
            why = (f"The folder with the Compose file (the list of what to start) was renamed from {gone[0]} to "
                   f"{here[0]['folder']}. Compose names a project after its folder, so the next start made a new "
                   "project beside the old one, and nobody stopped the old one.")
    return {"server": label(name), "memory": seen["memory"], "programs": largest, "folders": folders,
            "cause": cause, "why": why}


def by_host(events):
    servers = {}
    for event in events:
        if "host" not in event:
            continue
        entry = servers.setdefault(event["host"], {"seen": None, "extra": [], "stopped": [], "compared": [],
                                                   "removed": [], "named": [], "failed": "", "recap": None,
                                                   "step": "waiting"})
        if event["type"] == "start":
            continue
        if event["type"] == "recap":
            entry["recap"] = {k: event.get(k, 0) for k in ("ok", "changed", "failures", "unreachable")}
            entry["step"] = "done"
        if event["type"] != "result":
            continue
        task, item = event["task"], event.get("item")
        entry["step"] = STEPS.get(task, task)
        if event["status"] == "failed":
            entry["failed"] = event.get("msg", "failed")
        elif task == "server_facts":
            entry["seen"] = event
        elif task == "set_fact":
            entry["extra"] = event["ansible_facts"]["extra"]
        elif task == "stop_copy" and event["changed"]:
            entry["stopped"].append(item["project"])
        elif task == "compare_records":
            entry["compared"].append((item["project"], event["records"], event["missing"]))
        elif task == "file" and event["changed"]:
            entry["removed"].append(item["project"])
        elif task == "lineinfile" and event["changed"]:
            entry["named"].append((item["keep"], os.path.basename(os.path.dirname(item["compose_file"]))))
    return servers


def nothing_to_do(seen):
    indexers = [p for p in seen["copies"] if p["service"] == "indexer"]
    networks = {p["network"] for p in indexers}
    memory = seen["memory"]
    if len(indexers) > 1 and len(networks) > 1:
        asked = all(p["asked_lately"] for p in indexers)
        return (f"{NUMBERS.get(len(indexers))} on {len(networks)} networks"
                f"{', and apps ask both' if asked else ''}. Both are meant to run.")
    text = f"{NUMBERS.get(len(indexers), len(indexers))}."
    if memory["free"] < host.LOW * memory["total"] and not memory["low"]:
        text += f" Only {memory['free']} MB free, but {memory['available']} MB available: no shortage."
    return text


def describe(entry, would):
    """Sentences for one server. `would` is True for the try-out."""
    lines = []
    seen = entry["seen"]
    copies = {p["project"]: p for p in seen["copies"] if p["service"] == "indexer"} if seen else {}
    newest = max((p["started"] for p in copies.values()), default=None)
    for extra in entry["extra"]:
        project = extra["project"]
        if project in entry["stopped"]:
            copy = copies.get(project, {})
            age = "newer" if copy.get("started") == newest else "older"
            asked = "apps ask it" if copy.get("asked_lately") else "no app asks it"
            lines.append(f"{'Would stop' if would else 'Stopped'} the indexer of project {project} "
                         f"({age}, {copy.get('network')} network, {asked}).")
        for _, records, missing in (c for c in entry["compared"] if c[0] == project):
            if missing:
                lines.append(f"{'Would keep' if would else 'Kept'} its data folder: {plural(len(missing), 'record')} "
                             f"exist only there ({ranges(missing)}).")
            elif project in entry["removed"]:
                lines.append(f"{'Would remove' if would else 'Removed'} its data folder: all {records:,} records "
                             "are also in the copy that stays.")
    for name, folder in entry["named"]:
        lines.append(f"{'Would write' if would else 'Wrote'} name: {name} into {folder}/compose.yaml.")
    return lines


def tryout(rule, result):
    hosts = by_host(result["events"])
    servers, dark = [], []
    for name in sorted(world.SERVERS):
        entry = hosts.get(name)
        if entry is None or entry["seen"] is None:
            servers.append({"server": label(name), "lines": ["Could not be read."], "dark": "", "changes": False})
            continue
        lines = describe(entry, would=True)
        gone = sorted({e["network"] for e in entry["extra"] if e["dark"]})
        warning = ""
        if gone:
            warning = (f"The {' and '.join(gone)} network on {label(name)} would go dark: apps are asking the copy "
                       "this rule stops.")
            dark.append(f"the {' and '.join(gone)} network on {label(name)}")
        servers.append({"server": label(name), "lines": lines or [nothing_to_do(entry["seen"])],
                        "dark": warning, "changes": bool(lines)})
    unread = any(s["lines"] == ["Could not be read."] for s in servers)
    safe = not dark and not unread and result["code"] == 0
    if safe:
        verdict = "Safe on all six: no network that apps use would go dark."
    elif dark:
        verdict = f"Not safe. This rule would take {' and '.join(dark)} offline."
    else:
        verdict = "The try-out did not finish. Nothing was changed."
    return {"rule": rule, "servers": servers, "safe": safe, "verdict": verdict,
            "command": result["command"], "seconds": result["seconds"]}


def run(kind, result, names, gone=()):
    """`gone` is {server: projects} no longer running: a killed run does not report every stop it made."""
    hosts = by_host(result["events"])
    for name, projects in dict(gone).items():
        if name in hosts:
            hosts[name]["stopped"] += [p for p in projects if p not in hosts[name]["stopped"]]
    broken = next((e["host"] for e in result["events"] if e["type"] == "broken"), None)
    servers = []
    for name in names:
        entry = hosts.get(name)
        if entry is None:
            servers.append({"server": label(name), "lines": ["Not reached."], "recap": None, "failed": ""})
            continue
        lines = describe(entry, would=False) if entry["seen"] else []
        recap = entry["recap"]
        if recap is None:
            lines = lines or ["Nothing was changed here before the run broke off."]
        elif not lines and not entry["failed"]:
            lines = ["Nothing changed."]
        servers.append({"server": label(name), "lines": lines, "recap": recap, "failed": entry["failed"]})
    kept = {name: missing for name, entry in hosts.items() for _, _, missing in entry["compared"] if missing}
    return {"kind": kind, "servers": servers, "broken": label(broken) if broken else None, "code": result["code"],
            "command": result["command"], "seconds": result["seconds"], "output": result["output"][-6000:]}, kept


def state_of(server_set):
    """What is left on each server: the programs, the data folders and the names written in the files."""
    state = {}
    for name in world.SERVERS:
        seen = host.facts(server_set.server(name))
        state[name] = {
            "programs": sorted(f"{p['project']}/{p['service']}" for p in seen["copies"]),
            "data": sorted(d["project"] for d in seen["data"]),
            "names": sorted(f["name_line"] for f in seen["folders"] if f["name_line"]),
        }
    return state


def predicted(before, result):
    """The state the try-out says a whole run would leave."""
    state = {name: {k: list(v) for k, v in entry.items()} for name, entry in before.items()}
    for name, entry in by_host(result["events"]).items():
        for project in entry["stopped"]:
            state[name]["programs"] = [p for p in state[name]["programs"] if p != f"{project}/indexer"]
        for project in entry["removed"]:
            state[name]["data"].remove(project)
        state[name]["names"] = sorted(set(state[name]["names"]) | {name for name, _ in entry["named"]})
    return state
