"""Decide, step by step, whether a Dockerfile build hits the layer cache for a given commit, and why not."""

import difflib
import re
from dataclasses import dataclass, field
from fnmatch import fnmatch

KNOWN = {"FROM", "RUN", "COPY", "ADD", "ARG", "ENV", "WORKDIR", "CMD", "ENTRYPOINT", "EXPOSE", "USER", "LABEL",
         "HEALTHCHECK", "VOLUME", "SHELL", "STOPSIGNAL", "ONBUILD", "MAINTAINER"}

# (pattern in a RUN line, manifest files it needs, sample seconds)
INSTALLS = [
    (r"\bnpm (ci|install)\b", ["package.json", "package-lock.json"], 95),
    (r"\bpnpm (install|i)\b", ["package.json", "pnpm-lock.yaml"], 70),
    (r"\byarn( install)?\b(?! (build|run|test))", ["package.json", "yarn.lock"], 80),
    (r"\bpip3? install\b.*-r\s+\S+", ["requirements.txt"], 75),
    (r"\bgo mod download\b", ["go.mod", "go.sum"], 55),
    (r"\bbundle install\b", ["Gemfile", "Gemfile.lock"], 110),
]
OTHER_COSTS = [(r"\b(apt-get|apk) ", 40), (r"\b(build|compile|tsc|go build|cargo)\b", 120), (r"\btest\b", 60)]
NOISE = [".git/*", "*.log", "*.md", "docs/*", "coverage/*", ".env*", "node_modules/*", ".github/*"]


class BadInput(ValueError):
    pass


@dataclass
class Step:
    line: int
    op: str
    args: str
    stage: int

    @property
    def text(self) -> str:
        return f"{self.op} {self.args}"


@dataclass
class Commit:
    changed: list[str] = field(default_factory=list)
    changed_args: list[str] = field(default_factory=list)
    cold: bool = False


def parse(dockerfile: str) -> list[Step]:
    steps, buf, start, stage = [], "", 0, -1
    for n, raw in enumerate(dockerfile.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        start = start or n
        if s.endswith("\\"):
            buf += s[:-1].strip() + " "
            continue
        full, buf = buf + s, ""
        op, _, args = full.partition(" ")
        op = op.upper()
        if op not in KNOWN:
            raise BadInput(f"line {start}: '{op}' is not a Dockerfile instruction. Check the spelling, or add '\\' "
                           "to the line above if this continues it.")
        if op == "FROM":
            stage += 1
        elif stage < 0 and op != "ARG":
            raise BadInput(f"line {start}: {op} comes before any FROM. Start the file with 'FROM <image>'.")
        steps.append(Step(start, op, args.strip(), max(stage, 0)))
        start = 0
    if stage < 0:
        raise BadInput("no FROM line found. Paste a whole Dockerfile.")
    return steps


def ignored(path: str, dockerignore: str) -> bool:
    out = False
    for raw in dockerignore.splitlines():
        pat = raw.strip()
        if not pat or pat.startswith("#"):
            continue
        negate = pat.startswith("!")
        pat = pat.lstrip("!").removeprefix("**/").rstrip("/")
        if fnmatch(path, pat) or path.startswith(pat + "/") or fnmatch(path.rsplit("/", 1)[-1], pat):
            out = not negate
    return out


def copy_sources(args: str) -> tuple[str | None, list[str]]:
    parts = args.replace("[", " ").replace("]", " ").replace(",", " ").replace('"', " ").split()
    from_stage = next((p.split("=", 1)[1] for p in parts if p.startswith("--from=")), None)
    paths = [p for p in parts if not p.startswith("--")]
    return from_stage, paths[:-1]


def matches(path: str, source: str) -> bool:
    src = source.removeprefix("./").rstrip("/")
    if src in (".", "", "*"):
        return True
    return fnmatch(path, src) or path.startswith(src + "/")


def install_of(step: Step):
    if step.op != "RUN":
        return None
    return next((i for i in INSTALLS if re.search(i[0], step.args)), None)


def seconds(step: Step) -> int:
    if step.op == "FROM":
        return 8
    if step.op in ("COPY", "ADD"):
        return 2
    if step.op != "RUN":
        return 0
    inst = install_of(step)
    if inst:
        return inst[2]
    return next((s for pat, s in OTHER_COSTS if re.search(pat, step.args)), 10)


def uses(text: str, name: str) -> bool:
    return re.search(rf"\$\{{?{re.escape(name)}\b", text) is not None


def simulate(dockerfile: str, dockerignore: str, commit: Commit) -> list[dict]:
    steps = parse(dockerfile)
    context = [p for p in commit.changed if not ignored(p, dockerignore)]
    names = {}
    dirty_stages: set[int] = set()
    out, broken, live_args = [], None, []
    for st in steps:
        if st.op == "FROM":
            parts = st.args.split()
            if len(parts) >= 3 and parts[-2].upper() == "AS":
                names[parts[-1]] = st.stage
            base = parts[0] if parts else ""
            broken = names.get(base) if names.get(base) in dirty_stages else None
            broken = {"line": st.line} if broken is not None else None
            live_args = []
        miss, cause, why, files = False, None, "", []
        if st.op == "ARG":
            name = st.args.split("=")[0]
            if name in commit.changed_args:
                live_args.append(name)
        if commit.cold:
            miss, cause, why = True, "cold", "this runner started with an empty cache"
        elif broken:
            miss, cause = True, "downstream"
            why = f"an earlier step (line {broken['line']}) missed, so everything built on it runs again"
        elif st.op in ("COPY", "ADD"):
            from_stage, sources = copy_sources(st.args)
            if from_stage is not None:
                idx = names.get(from_stage, int(from_stage) if from_stage.isdigit() else -1)
                if idx in dirty_stages:
                    miss, cause, why = True, "stage", f"stage '{from_stage}' was rebuilt, so the copied files are new"
            else:
                files = [p for p in context if any(matches(p, s) for s in sources)]
                if files:
                    miss, cause = True, "files"
                    shown = ", ".join(files[:3]) + (f" and {len(files) - 3} more" if len(files) > 3 else "")
                    noun = "a changed file" if len(files) == 1 else "changed files"
                    why = f"{st.op} {' '.join(sources)} includes {noun}: {shown}"
        elif st.op in ("RUN", "ENV"):
            hit = [a for a in live_args if st.op == "RUN" or uses(st.args, a)]
            if hit:
                miss, cause = True, "arg"
                why = (f"build arg {hit[0]} changed, and every RUN after 'ARG {hit[0]}' gets it as an "
                       "environment variable")
        if miss:
            broken = broken or {"line": st.line}
            dirty_stages.add(st.stage)
        cost = seconds(st) if miss else 0
        out.append({"line": st.line, "stage": st.stage, "text": st.text, "hit": not miss, "cause": cause,
                    "why": why, "seconds": cost, "files": files})
    return out


def total(steps: list[dict]) -> int:
    return sum(s["seconds"] for s in steps)


def reorder_installs(lines: list[str]) -> tuple[list[str], str | None]:
    """Copy the manifests and install before a whole-tree COPY."""
    for i, line in enumerate(lines):
        m = re.match(r"\s*COPY\s+(?:--chown=\S+\s+)?\.\s+(\S+)\s*$", line)
        if not m:
            continue
        for j in range(i + 1, len(lines)):
            if lines[j].lstrip().startswith("FROM "):
                break
            if not lines[j].lstrip().startswith("RUN ") or lines[j].rstrip().endswith("\\"):
                continue
            inst = install_of(Step(j, "RUN", lines[j].strip()[4:], 0))
            if inst:
                dest = m.group(1).rstrip("/") + "/"
                manifest = f"COPY {' '.join(inst[1])} {dest}"
                new = lines[:i] + [manifest, lines[j]] + lines[i:j] + lines[j + 1:]
                return new, (f"Copy {' and '.join(inst[1])} and run the install before 'COPY . {m.group(1)}', so a "
                             "source change no longer reinstalls dependencies.")
    return lines, None


def sink_args(lines: list[str], changed_args: list[str]) -> tuple[list[str], str | None]:
    """Move a per-commit ARG (and the ENV lines that read it) down to its first real use."""
    moved = []
    for name in changed_args:
        decl = next((i for i, x in enumerate(lines) if re.match(rf"\s*ARG\s+{re.escape(name)}\b", x)), None)
        if decl is None:
            continue
        end = next((i for i in range(decl + 1, len(lines)) if lines[i].lstrip().startswith("FROM ")), len(lines))
        block = [lines[decl]]
        rest = []
        for x in lines[decl + 1:end]:
            (block if x.lstrip().startswith("ENV ") and uses(x, name) and not x.rstrip().endswith("\\")
             else rest).append(x)
        at = next((i for i, x in enumerate(rest) if uses(x, name)), None)
        if at is None:
            at = next((i for i, x in enumerate(rest) if re.match(r"\s*(CMD|ENTRYPOINT)\b", x)), len(rest))
        else:
            while at > 0 and rest[at - 1].rstrip().endswith("\\"):
                at -= 1
        new = lines[:decl] + rest[:at] + block + rest[at:] + lines[end:]
        if new != lines:
            lines = new
            moved.append(name)
    if not moved:
        return lines, None
    return lines, (f"Declare {', '.join(moved)} at the point it is first needed instead of near the top, so a new "
                   "value only rebuilds what follows.")


def noise_patterns(changed: list[str], dockerignore: str) -> list[str]:
    found = []
    for pat in NOISE:
        if any(not ignored(p, dockerignore) and ignored(p, pat.removesuffix("/*")) for p in changed):
            found.append(pat.removesuffix("/*"))
    return found


def analyze(dockerfile: str, dockerignore: str, commit: Commit) -> dict:
    before = simulate(dockerfile, dockerignore, commit)
    lines, ignore, remote = dockerfile.splitlines(), dockerignore, commit.cold
    # A cold runner is fixed first by sharing the cache; the other fixes are judged on a warm one.
    warm = Commit(commit.changed, commit.changed_args, False)
    best = total(simulate(dockerfile, ignore, warm))
    fixes = []
    if remote:
        fixes.append({"title": "Share the layer cache between runners",
                      "detail": "Every job starts on a fresh machine, so no layer is ever reused. Point the builder "
                                "at a persistent or registry-backed cache.",
                      "saves": total(before) - best})
    extra = noise_patterns(commit.changed, ignore)
    if extra:
        added = (ignore.rstrip() + "\n" if ignore.strip() else "") + "\n".join(extra) + "\n"
        got = total(simulate("\n".join(lines), added, warm))
        if got < best:
            fixes.append({"title": "Keep files the image never needs out of the build context",
                          "detail": f"Add to .dockerignore: {', '.join(extra)}", "saves": best - got})
            ignore, best = added, got
    new, note = reorder_installs(lines)
    if note:
        got = total(simulate("\n".join(new), ignore, warm))
        if got < best:
            fixes.append({"title": "Install dependencies before copying the source", "detail": note,
                          "saves": best - got})
            lines, best = new, got
    new, note = sink_args(lines, commit.changed_args)
    if note:
        got = total(simulate("\n".join(new), ignore, warm))
        if got < best:
            fixes.append({"title": "Move the changing build arg down", "detail": note, "saves": best - got})
            lines, best = new, got
    after = simulate("\n".join(lines), ignore, warm)
    fixed = "\n".join(lines) + "\n"
    diff = "".join(difflib.unified_diff(
        (dockerfile.rstrip("\n") + "\n").splitlines(True), fixed.splitlines(True), "Dockerfile", "Dockerfile (fixed)"))
    first = next((s for s in before if not s["hit"]), None)
    root = first["cause"] if first else None
    return {"before": before, "after": after, "seconds_before": total(before), "seconds_after": total(after),
            "first_miss": first, "root_cause": root, "fixes": fixes, "diff": diff, "dockerfile_fixed": fixed,
            "dockerignore_fixed": ignore}
