"""Turns a rehearsed plan into a shell script that asks before every step."""
from shlex import quote

HEAD = """#!/usr/bin/env bash
# {title}
# Rehearsed against the files of this release: nothing breaks at any step.{partly}
# Errors stop after about {minutes} minutes. Every step waits for you.
set -euo pipefail
{needs}
step() {{ printf '\\n%s\\n' "$1"; read -r -p 'Enter runs it, Ctrl-C stops here. ' _; }}
by_hand() {{ printf '\\n%s\\n%s\\n' "$1" "$(cat)"; read -r -p 'Do this by hand, then press Enter. ' _ </dev/tty; }}
"""


def script(title: str, rehearsal: dict, partly_checked: bool) -> str:
    steps = [s for s in rehearsal["steps"] if not s["skip"]]
    needs = []
    if any(s["kind"] == "ddl" for s in steps):
        needs.append(': "${DB_HOST:?set it to the writer endpoint}" "${DB_NAME:?set it}" "${DB_USER:?set it}"')
    if any("$CLUSTER" in s["command"] for s in steps):
        needs.append(': "${CLUSTER:?set it to the ECS cluster}"')
    out = [HEAD.format(title=" ".join(title.split()), minutes=round(rehearsal["minutes"]), needs="\n".join(needs),
                       partly="\n# Some files were missing or unreadable. Read the list on the screen first."
                       if partly_checked else "")]
    for n, s in enumerate(steps, 1):
        by_hand = s["kind"] in ("git_revert", "flag_off")
        title = quote(f"{n}. {s['title']}")
        if by_hand:
            out.append(f"by_hand {title} <<'BY_HAND'\n{s['command']}\nBY_HAND\n")
            continue
        for p in s["problems"]:
            if p["level"] == "look":
                out.append("printf '\\n%s\\n' " + quote("Look at this before the next step: " + p["text"]))
        out.append(f"step {title}")
        if s["kind"] == "ddl":
            mark = "END_OF_SQL"
            while mark in s["sql"]:
                mark += "_"
            out.append(f"mysql -h \"$DB_HOST\" -u \"$DB_USER\" -p \"$DB_NAME\" <<'{mark}'\n"
                       f"SET SESSION lock_wait_timeout = 5;\n{s['sql'].strip()}\n{mark}")
        else:
            out.append(s["command"])
        out.append("")
    return "\n".join(out)
