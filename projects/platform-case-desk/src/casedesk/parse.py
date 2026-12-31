"""Splits pasted command output into commands and reads the tables of the ones the rules know."""
import re

KNOWN = {
    "version": "oc get clusterversion",
    "operators": "oc get co",
    "nodes": "oc get nodes",
    "pools": "oc get mcp",
    "pdbs": "oc get pdb -A",
    "vms": "oc get vmi -A -o wide",
    "gitops": "oc get applications.argoproj.io -A",
    "clusters": "oc get managedcluster",
    "events": "oc get events -A",
    "kernel": "journalctl -k",
    "multipath": "multipath -ll",
    "links": "ip -s link",
    "sel": "ipmitool sel list",
}
ALIASES = {"oc get clusteroperators": "operators", "oc get machineconfigpool": "pools", "dmesg": "kernel"}
TABLES = {
    "operators": ("NAME", "AVAILABLE", "PROGRESSING", "DEGRADED"),
    "nodes": ("NAME", "STATUS"),
    "pools": ("NAME", "UPDATED", "UPDATING", "DEGRADED"),
    "pdbs": ("NAMESPACE", "NAME", "ALLOWED DISRUPTIONS"),
    "vms": ("NAMESPACE", "NAME", "NODENAME", "LIVE-MIGRATABLE"),
    "gitops": ("NAME", "SYNC STATUS", "HEALTH STATUS"),
    "clusters": ("NAME", "AVAILABLE"),
    "version": ("NAME", "VERSION"),
}


class Bad(ValueError):
    pass


def which(command: str) -> str | None:
    command = " ".join(command.split())
    for key, known in [*((k, v) for k, v in KNOWN.items()), *((v, k) for k, v in ALIASES.items())]:
        if command == known or command.startswith(known + " "):
            return key
    return None


def sections(text: str) -> tuple[dict[str, list[tuple[int, str]]], list[str]]:
    found: dict[str, list[tuple[int, str]]] = {}
    unknown, current = [], None
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("$ "):
            current = which(line[2:])
            if current is None:
                unknown.append(line[2:].strip()[:80])
            else:
                found.setdefault(current, [])
        elif current and line.strip():
            found[current].append((number, line.rstrip()))
    if not found:
        raise Bad("No known command found. Start each block with its command on its own line, for example: $ oc get co")
    return found, unknown


def table(key: str, lines: list[tuple[int, str]]) -> list[dict]:
    """oc prints fixed-width columns, so cells are cut at the positions of the header words."""
    if not lines or lines[0][1].startswith("No resources found"):
        return []
    header = lines[0][1]
    starts = [m.start() for m in re.finditer(r"\S+(?: \S+)*", header)]
    names = [header[a:b].strip() for a, b in zip(starts, [*starts[1:], len(header)], strict=True)]
    missing = [c for c in TABLES[key] if c not in names]
    if missing:
        raise Bad(f"$ {KNOWN[key]}: no {missing[0]} column in line {lines[0][0]}. Paste the output with its header.")
    rows = []
    for number, line in lines[1:]:
        cells = {n: line[a:b].strip() for n, a, b in zip(names, starts, [*starts[1:], None], strict=True)}
        rows.append({**cells, "_line": number, "_text": " ".join(line.split())})
    return rows
