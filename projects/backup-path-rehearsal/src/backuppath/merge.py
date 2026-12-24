"""Apply a few commands to a config text the way the device would, so a proposal can be read back and rehearsed."""

from __future__ import annotations

import re

from . import parse_junos

# Settings with one value: a new line replaces the old one instead of joining it.
SINGLE = re.compile(
    r"^(mtu( \S+(?= \d))?|ospf cost|jumboframe enable|stp instance 0 (priority|cost)|vrrp vrid \d+ priority|rule \d+|"
    r"traffic-filter acl \S+ (?=inbound|outbound)|bandwidth-reference)\b"
)


def _key(line: str) -> str:
    m = SINGLE.match(line)
    return m.group(0).strip() if m else ""


def apply(vendor: str, text: str, commands: list[str]) -> str:
    return _junos(text, commands) if vendor == "junos" else _blocks(text, commands, vendor)


def _junos(text: str, commands: list[str]) -> str:
    if parse_junos.is_curly(text):
        text = "\n".join(c for _, c in parse_junos.curly_to_set(text, "config"))
    lines = [ln.rstrip() for ln in text.splitlines()]
    for c in commands:
        verb, _, path = c.partition(" ")
        if verb == "set":
            head, _, _last = path.rpartition(" ")
            if re.search(r" (priority|metric|mtu)$", head):
                lines = [ln for ln in lines if not re.match(rf"set {re.escape(head)} \d+$", ln)]
            if c not in lines:
                lines.append(c)
        elif verb == "delete":
            lines = [ln for ln in lines if ln != f"set {path}" and not ln.startswith(f"set {path} ")]
        elif verb == "deactivate":
            lines.append(c)
        elif verb == "activate":
            lines = [ln for ln in lines if ln != f"deactivate {path}"]
    return "\n".join(lines) + "\n"


def _blocks(text: str, commands: list[str], vendor: str) -> str:
    lines = [ln.rstrip() for ln in text.splitlines()]
    header = None
    for c in commands:
        if not c.startswith(" "):
            header = None
            if re.match(r"(interface|acl|ospf)\b", c):
                header = c
                if c not in lines:
                    at = _tail(lines)
                    lines[at:at] = [c, "#" if vendor == "huawei" else "!"]
                continue
            if not _replace(lines, 0, len(lines), c, ""):
                lines.insert(_tail(lines), c)
            continue
        start = lines.index(header) + 1 if header else 0
        end = start
        while end < len(lines) and lines[end].startswith(" "):
            end += 1
        if not _replace(lines, start, end, c.strip(), " "):
            lines.insert(end, " " + c.strip())
    return "\n".join(lines) + "\n"


def _tail(lines: list[str]) -> int:
    """Where a new top-level line goes: before a closing `return` or `end`."""
    for i in range(len(lines) - 1, -1, -1):
        if lines[i] in ("return", "end"):
            return i
        if lines[i] and lines[i] != "#":
            break
    return len(lines)


def _replace(lines: list[str], start: int, end: int, command: str, pad: str) -> bool:
    """Handle `undo x` and single-valued settings. True when nothing is left to add."""
    if command.startswith(("undo ", "no ")):
        what = command.split(" ", 1)[1]
        for i in range(end - 1, start - 1, -1):
            if lines[i].startswith(pad + what) and lines[i][len(pad + what) :][:1] in ("", " "):
                del lines[i]
        return True
    key = _key(command)
    for i in range(start, end):
        if lines[i] == pad + command:
            return True
        if key and lines[i].startswith(pad + key + " "):
            lines[i] = pad + command
            return True
    return False
