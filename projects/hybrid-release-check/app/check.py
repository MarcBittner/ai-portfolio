"""One release, two kinds of target: clusters synced by Argo CD and servers run by Ansible/AWX.

CLI (exit 0 promote, 1 hold, 2 bad input):
  python -m app.check --tested repo@sha256:... [--commit SHA] [--argo apps.json] [--recap awx.log] [--hosts a,b]
"""
import argparse
import json
import re
import sys
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*m")
RECAP = re.compile(r"^\s*(\S+)\s*:\s*ok=(\d+)\s+changed=(\d+)\s+unreachable=(\d+)\s+failed=(\d+)(.*)$")
TASK = re.compile(r"^TASK \[(.+?)\]")
FATAL = re.compile(r"^(?:fatal|failed): \[([^\]\s]+)[^\]]*\]:?\s*(.*)$")
NAME = re.compile(r"[^A-Za-z0-9._/:@-]")


class BadInput(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field, self.message = field, message


def word(value):
    """A name that goes into a suggested shell command."""
    return NAME.sub("_", str(value))[:200].lstrip("-") or "_"


def split_image(image):
    name, _, digest = image.strip().partition("@")
    tag = ""
    if ":" in name.rsplit("/", 1)[-1]:
        name, tag = name.rsplit(":", 1)
    return name, tag, digest


def parse_recap(text):
    hosts, why, task = {}, {}, ""
    for line in ANSI.sub("", text).splitlines():
        if m := TASK.match(line):
            task = m[1]
        elif m := FATAL.match(line):
            why[m[1]] = {"task": task, "message": m[2][:240]}
        elif line.strip() == "...ignoring" and why:
            why.popitem()
        elif m := RECAP.match(line):
            host, rest = m[1], m[6]
            counts = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", rest)}
            new = {"ok": int(m[2]), "changed": int(m[3]), "unreachable": int(m[4]), "failed": int(m[5]),
                   "rescued": counts.get("rescued", 0), "ignored": counts.get("ignored", 0)}
            old = hosts.get(host)
            hosts[host] = {k: v + old[k] for k, v in new.items()} if old else new
    if text.strip() and not hosts:
        raise BadInput("recap", "No PLAY RECAP host line found. Paste the job output including its PLAY RECAP.")
    return hosts, why


def obj(value):
    return value if isinstance(value, dict) else {}


def seq(value):
    return value if isinstance(value, list) else []


def parse_apps(text):
    if not text.strip():
        return []
    try:
        data = json.loads(text)
    except (json.JSONDecodeError, RecursionError) as e:
        where = f" (line {e.lineno})" if isinstance(e, json.JSONDecodeError) else ""
        raise BadInput("argo", f"Not valid JSON{where}. Paste the output of: argocd app get NAME -o json") from None
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        data = data["items"]
    apps = data if isinstance(data, list) else [data]
    if not apps or not all(obj(a).get("status") and obj(obj(a).get("metadata")).get("name") for a in apps):
        raise BadInput("argo", "Each application needs metadata.name and status, as argocd app get -o json prints it.")
    return apps


def check(tested="", commit="", argo="", recap="", hosts=""):
    tested, commit = tested.strip(), commit.strip()
    apps = parse_apps(argo)
    ran, why = parse_recap(recap)
    expected = [h for h in re.split(r"[\s,]+", hosts) if h]
    if not apps and not ran and not expected:
        raise BadInput("argo", "Nothing to check. Paste Argo CD application JSON, a PLAY RECAP, or both.")
    repo, _, digest = split_image(tested)
    if apps and not (repo and digest.startswith("sha256:")):
        raise BadInput("tested", "Give the tested image with its digest: repository@sha256:...")

    targets, holds, warnings, commands, unchecked = [], [], [], [], []

    def target(kind, name, where, problems):
        targets.append({"kind": kind, "name": name, "where": where, "problems": problems})
        holds.extend(f"{name}: {p}" for p in problems)

    for app in apps:
        meta, status, spec = obj(app["metadata"]), obj(app["status"]), obj(app.get("spec"))
        name, dest = str(meta["name"]), obj(spec.get("destination"))
        sync, health = obj(status.get("sync")), obj(status.get("health")).get("status", "Unknown")
        state, problems = sync.get("status", "Unknown"), []
        if state != "Synced":
            drift = [f"{r.get('kind')}/{r.get('name')}" for r in map(obj, seq(status.get("resources")))
                     if r.get("status") == "OutOfSync"]
            problems.append(f"sync is {state}" + (f" ({', '.join(drift[:6])})" if drift else ""))
            commands.append(f"argocd app diff {word(name)}")
        if health != "Healthy":
            problems.append(f"health is {health}")
        operation = obj(status.get("operationState"))
        if operation.get("phase") in ("Failed", "Error"):
            problems.append(f"last sync {operation['phase'].lower()}: {str(operation.get('message', ''))[:200]}")
        running = [str(i) for i in seq(obj(status.get("summary")).get("images")) if split_image(str(i))[0] == repo]
        if not running:
            problems.append(f"does not run {repo}")
        for image in running:
            _, tag, found = split_image(image)
            if not found:
                problems.append(f"runs tag '{tag or 'latest'}' with no digest, so the tested build cannot be proven")
            elif found != digest:
                problems.append(f"runs {found[:19]}, not the tested {digest[:19]}")
        revision = str(sync.get("revision", ""))
        if commit and not (len(commit) >= 7 and revision.startswith(commit)):
            problems.append(f"is at commit {revision[:12] or 'unknown'}, not {commit[:12]}")
        if problems:
            commands.append(f"argocd app history {word(name)}   # pick the ID to go back to")
            if state != "Synced":
                commands.append(f"argocd app sync {word(name)}" + (f" --revision {word(commit)}" if commit else ""))
        target("cluster app", name, str(dest.get("name") or dest.get("server") or ""), problems)

    rerun = []
    for host, c in ran.items():
        problems = []
        cause = why.get(host)
        detail = f" at task '{cause['task']}': {cause['message']}" if cause else ""
        if c["unreachable"]:
            problems.append("unreachable, nothing was applied" + detail)
        if c["failed"]:
            problems.append(f"{c['failed']} task(s) failed" + detail)
        if problems:
            rerun.append(host)
        if c["ignored"]:
            warnings.append(f"{host}: {c['ignored']} failure(s) were ignored by the playbook; read them before release")
        if c["rescued"]:
            warnings.append(f"{host}: {c['rescued']} task(s) went through a rescue block")
        target("server", host, f"ok={c['ok']} changed={c['changed']}", problems)
    for host in dict.fromkeys(expected):
        if host not in ran:
            rerun.append(host)
            target("server", host, "not in the job", ["expected, but the job never ran on it"])
    if rerun:
        commands.append(f"ansible-playbook site.yml --limit {','.join(map(word, rerun))}   # or relaunch in AWX with this limit")

    if not apps:
        unchecked.append("No cluster was checked: no Argo CD JSON was given.")
    if not ran and not expected:
        unchecked.append("No server was checked: no job output was given.")
    if apps and not commit:
        unchecked.append("Git commit was not compared: none was given.")
    if ran and not expected:
        unchecked.append("Skipped servers cannot be noticed: no expected host list was given.")
    return {"verdict": "HOLD" if holds else "PROMOTE", "tested": tested, "targets": targets, "reasons": holds,
            "warnings": warnings, "not_checked": unchecked, "commands": commands}


def main(argv=None):
    p = argparse.ArgumentParser(prog="python -m app.check")
    p.add_argument("--tested", default="")
    p.add_argument("--commit", default="")
    p.add_argument("--hosts", default="")
    p.add_argument("--argo")
    p.add_argument("--recap")
    a = p.parse_args(argv)
    try:
        text = {k: Path(v).read_text(encoding="utf-8") if (v := getattr(a, k)) else "" for k in ("argo", "recap")}
        result = check(a.tested, a.commit, hosts=a.hosts, **text)
    except (BadInput, OSError, UnicodeError) as e:
        print(f"bad input: {e}", file=sys.stderr)
        return 2
    print(result["verdict"])
    for label, key in (("hold", "reasons"), ("warning", "warnings"), ("not checked", "not_checked"), ("run", "commands")):
        for line in result[key]:
            print(f"  {label}: {line}")
    return 1 if result["reasons"] else 0


if __name__ == "__main__":
    sys.exit(main())
