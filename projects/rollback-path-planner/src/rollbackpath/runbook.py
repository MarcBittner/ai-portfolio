"""Turns a rehearsed plan into a shell script that asks before every step."""
from shlex import quote

HEAD = """#!/usr/bin/env bash
# {title}
# Rehearsed against the files of this release: nothing breaks at any step.{partly}
# {done} after about {minutes} minutes, by the estimates in settings.yaml. Every step waits for you.
set -euo pipefail
{needs}
step() {{ printf '\\n%s\\n' "$1"; read -r -p 'Enter runs it, Ctrl-C stops here. ' _; }}
by_hand() {{ printf '\\n%s\\n%s\\n' "$1" "$(cat)"; read -r -p 'Do this by hand, then press Enter. ' _ </dev/tty; }}
"""


def _mark(word: str, text: str) -> str:
    while word in text:
        word += "_"
    return word


def script(title: str, rehearsal: dict, partly_checked: bool) -> str:
    steps = [s for s in rehearsal["steps"] if not s["skip"]]
    needs = []
    if any(s["kind"] == "ddl" for s in steps):
        needs.append(': "${DB_HOST:?set it to the writer endpoint}" "${DB_NAME:?set it}" "${DB_USER:?set it}"')
    if any("$CLUSTER" in s["command"] for s in steps):
        needs.append(': "${CLUSTER:?set it to the ECS cluster}"')
    out = [HEAD.format(title=" ".join(title.split()), minutes=round(rehearsal["minutes"]),
                       done="The old release is back" if rehearsal["rolled_back"] else "Errors stop", needs="\n".join(needs),
                       partly="\n# Some files were missing or unreadable. Read the list on the screen first."
                       if partly_checked else "")]
    for n, s in enumerate(steps, 1):
        by_hand = s["kind"] in ("git_revert", "flag_off")
        title = quote(f"{n}. {s['title']}")
        if by_hand:
            mark = _mark("BY_HAND", s["command"])
            out.append(f"by_hand {title} <<'{mark}'\n{s['command']}\n{mark}\n")
            continue
        for p in s["problems"]:
            if p["level"] == "look":
                out.append("printf '\\n%s\\n' " + quote("Look at this before the next step: " + p["text"]))
        out.append(f"step {title}")
        if s["kind"] == "ddl":
            mark = _mark("END_OF_SQL", s["sql"])
            out.append(f"mysql -h \"$DB_HOST\" -u \"$DB_USER\" -p \"$DB_NAME\" <<'{mark}'\n"
                       f"SET SESSION lock_wait_timeout = 5;\n{s['sql'].strip()}\n{mark}")
        else:
            out.append(s["command"])
        out.append("")
    return "\n".join(out)
