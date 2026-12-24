#!/usr/bin/env python3
"""Turn a push (or a list, or everything) into the projects-ci job matrix.

  plan.py --before SHA --after SHA     projects changed between two commits
  plan.py --projects "a b"             these projects
  plan.py --all                        every project (about 10 hours for 1,950 of them)
  plan.py --all --part 3/7             the fourth of seven parts; a project stays in its part

One job per project, or groups sharing a toolchain when there are more than GROUP_OVER.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import zlib

GROUP_OVER = 40
GROUP_SIZE = 8  # grows by itself when the groups would pass MAX_JOBS
MAX_JOBS = 200  # GitHub's matrix cap is 256
WEB_DIRS = ("web", "frontend", "ui")


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def changed(before, after):
    out = git("diff", "--name-only", "--no-renames", before, after, "--", "projects")
    return sorted({p.split("/")[1] for p in out.splitlines() if p.count("/") >= 2})


def tree():
    files = {}
    for line in git("ls-tree", "-r", "--name-only", "HEAD", "projects/").splitlines():
        parts = line.split("/", 2)
        if len(parts) == 3:
            files.setdefault(parts[1], set()).add(parts[2])
    return files


def read(project, name):
    with open(os.path.join("projects", project, name), encoding="utf-8") as f:
        return f.read()


def tools(files, read_file):
    """Toolchains one project needs, or None when nothing says how to test it."""
    t = {}
    has_ci = "ci.sh" in files
    if has_ci:
        m = re.search(r"^# ci-tools: *(.*)$", read_file("ci.sh"), re.M)
        for word in m.group(1).split() if m else []:
            name, _, version = word.partition("=")
            t[name] = version or {"python": "3.11", "node": "22", "go": "stable", "java": "21"}.get(name, True)
    if "pyproject.toml" in files:
        t["python"] = "3.11"
    if "package.json" in files or any(f"{d}/package.json" in files for d in WEB_DIRS):
        pinned = "node" in t
        t.setdefault("node", "22")
    if "package.json" in files:
        pkg = json.loads(read_file("package.json"))
        if not pinned and re.search(r"node --test [^\s*&|;]+(?<!\.js)(?<!\.ts)(?<!\.mjs)(?=\s|&|;|$)", (pkg.get("scripts") or {}).get("test", "")):
            t["node"] = "20"  # Node 22 no longer accepts a directory after --test
        engine = (pkg.get("engines") or {}).get("node", "")
        m = re.match(r">=\s*(\d+)", engine)
        if m and int(m.group(1)) > int(t["node"]):
            t["node"] = m.group(1)
        if "package-lock.json" not in files and files & {"bun.lock", "bun.lockb"}:
            t["bun"] = True
    if "go.mod" in files:
        m = re.search(r"^go (\d+\.\d+)", read_file("go.mod"), re.M)
        t["go"] = m.group(1) if m else "stable"
    if files & {"build.gradle", "build.gradle.kts"}:
        t["java"], t["gradle"] = "21", True
    if "Cargo.toml" in files:
        t["rust"] = True
    if any(re.fullmatch(r"tests/[^/]+/[^/]+\.csproj", f) for f in files):
        t["dotnet"] = True
    if has_ci or t or files & {"composer.json", "Gemfile"}:
        return t
    return None


def build(projects, files, own, read_file):
    jobs, notes = [], []
    for p in projects:
        if p not in files:
            continue  # deleted by the push
        if p in own:
            notes.append(f"{p}: tested by {own[p]}")
            continue
        t = tools(files[p], lambda name, p=p: read_file(p, name))
        if t is None:
            notes.append(f"{p}: NOT TESTED, no recognised manifest and no ci.sh")
            continue
        jobs.append((p, t))
    if len(jobs) <= GROUP_OVER:
        return [entry(p, [p], t) for p, t in jobs], notes
    groups = {}
    for p, t in jobs:
        groups.setdefault(json.dumps(t, sort_keys=True), []).append(p)
    size = GROUP_SIZE
    while size < len(jobs) and sum(-(-len(ps) // size) for ps in groups.values()) > MAX_JOBS:
        size += 1
    out = []
    for key, ps in sorted(groups.items()):
        for i in range(0, len(ps), size):
            out.append(entry(f"group-{len(out) + 1}", ps[i:i + size], json.loads(key)))
    return out, notes


def entry(name, projects, t):
    sparse = "\n".join(["scripts/ci"] + [f"projects/{p}" for p in projects])
    return {"name": name, "projects": " ".join(projects), "sparse": sparse, **t}


def part_of(projects, part):
    n, of = map(int, part.split("/"))
    return [p for p in projects if zlib.crc32(p.encode()) % of == n % of]


def own_workflows(directory=".github/workflows"):
    return {f[: -len("-ci.yml")]: f for f in os.listdir(directory) if f.endswith("-ci.yml")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before")
    ap.add_argument("--after")
    ap.add_argument("--projects")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--part", default="0/1")
    a = ap.parse_args()
    files = tree()
    if a.all:
        projects = part_of(sorted(files), a.part)
    elif a.projects:
        projects = a.projects.split()
        unknown = [p for p in projects if p not in files]
        if unknown:
            sys.exit(f"no such project: {' '.join(unknown)}")
    else:
        projects = changed(a.before, a.after)
    jobs, notes = build(projects, files, own_workflows(), read)
    if len(jobs) > 256:
        sys.exit(f"{len(jobs)} jobs: over GitHub's 256-job matrix cap; too many different toolchains")
    for n in notes:
        print(f"::warning::{n}" if "NOT TESTED" in n else n)
    print(f"{len(projects)} projects, {len(jobs)} jobs")
    for j in jobs:
        print(f"  {j['name']}: {j['projects']}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"matrix={json.dumps({'include': jobs})}\nany={'true' if jobs else 'false'}\n")


if __name__ == "__main__":
    main()
