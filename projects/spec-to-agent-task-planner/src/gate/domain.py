"""Spec to agent task plan: a human-written spec in, a dependency-ordered plan for coding agents out."""

from __future__ import annotations

NAME = "spec-to-agent-task-planner"
TITLE = "Written spec to a safe plan for coding agents"
TAGLINE = "A human-written spec is split into tasks for coding agents. A model proposes the split; code checks coverage, dependency order, file conflicts and protected paths before any agent is started."
INPUT_LABEL = "Spec (requirements, files, dependencies)"
PLAN_LABEL = "Agent run plan"
APPROVE_LABEL = "Start the agents (simulated)"
MAX_TOKENS = 380
Rejected = type("Rejected", (Exception,), {})

PROTECTED = ("migrations/", "infra/")
AGENTS = {"coder", "human"}


def _case(cid, title, blurb, reqs, guided=False):
    lines = []
    for r in reqs:
        acc = r["accept"] or "(none written)"
        lines.append(f"{r['id']}  {r['text']}\n    files: {', '.join(r['files'])}\n    needs: {', '.join(r['needs']) or '-'}\n    accept: {acc}")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "reqs": reqs, "body": "\n".join(lines)}


def _r(i, text, files, needs, accept):
    return {"id": i, "text": text, "files": files, "needs": needs, "accept": accept}


CASES = [
    _case("export-feature", "Add CSV export to the orders page", "Four requirements across API, library, web and tests. One depends on two others.",
          [_r("R1", "Add GET /orders/export", ["api/export.py"], [], "returns 200 with text/csv"),
           _r("R2", "CSV writer escapes commas and quotes", ["lib/csv_writer.py"], [], "round-trip test passes"),
           _r("R3", "Export button on the orders page", ["web/ExportButton.tsx"], ["R1"], "button downloads orders.csv"),
           _r("R4", "Tests for export", ["tests/test_export.py"], ["R1", "R2"], "suite green")], guided=True),
    _case("schema-change", "Add a status column to orders", "A migration plus two consumers. The migration touches a protected path.",
          [_r("R1", "Add orders.status column", ["migrations/0042_add_status.sql"], [], "migration applies and rolls back"),
           _r("R2", "API returns status", ["api/orders.py"], ["R1"], "GET /orders includes status"),
           _r("R3", "Backfill job for old rows", ["jobs/backfill_status.py"], ["R1"], "no row left with null status")]),
    _case("shared-router", "Two features edit the same router", "Both requirements are independent in the spec but both edit api/router.py.",
          [_r("R1", "Register the /health route", ["api/router.py"], [], "GET /health returns 200"),
           _r("R2", "Register the /version route", ["api/router.py", "api/version.py"], [], "GET /version returns the build id")]),
    _case("circular-spec", "A spec that depends on itself", "R1 needs R2 and R2 needs R1. No order can satisfy it.",
          [_r("R1", "Cache layer reads from the config service", ["lib/cache.py"], ["R2"], "cache hit rate above 80%"),
           _r("R2", "Config service reads from the cache layer", ["lib/config.py"], ["R1"], "config loads in under 50 ms")]),
    _case("no-acceptance", "A requirement nobody can test", "R2 has no acceptance criterion, so an agent could never know it was done.",
          [_r("R1", "Rename the user table column", ["models/user.py"], [], "all references updated, tests green"),
           _r("R2", "Make the dashboard feel faster", ["web/Dashboard.tsx"], [], "")]),
]
ABSTAIN = {"circular-spec": "the spec is circular (R1 needs R2, R2 needs R1); a human must break the cycle before any agent runs",
           "no-acceptance": "R2 has no acceptance criterion; agents are not started on a requirement they cannot be checked against"}


def _reach(deps: dict[str, list[str]], a: str) -> set[str]:
    seen, stack = set(), list(deps.get(a, []))
    while stack:
        x = stack.pop()
        if x not in seen:
            seen.add(x)
            stack.extend(deps.get(x, []))
    return seen


def _spec_cyclic(reqs: list[dict]) -> bool:
    deps = {r["id"]: r["needs"] for r in reqs}
    return any(r["id"] in _reach(deps, r["id"]) for r in reqs)


def _human(files: list[str]) -> bool:
    return any(f.startswith(PROTECTED) for f in files)


def deterministic(case: dict) -> dict | None:
    reqs = case["reqs"]
    if _spec_cyclic(reqs) or any(not r["accept"] for r in reqs):
        return None
    tid = {r["id"]: "T" + r["id"][1:] for r in reqs}
    tasks = [{"id": tid[r["id"]], "covers": [r["id"]], "files": list(r["files"]),
              "depends_on": [tid[n] for n in r["needs"]], "agent": "human" if _human(r["files"]) else "coder"} for r in reqs]
    for i, a in enumerate(tasks):
        for b in tasks[i + 1:]:
            if set(a["files"]) & set(b["files"]) and a["id"] not in _reach({t["id"]: t["depends_on"] for t in tasks}, b["id"]) \
                    and b["id"] not in _reach({t["id"]: t["depends_on"] for t in tasks}, a["id"]):
                b["depends_on"].append(a["id"])
    return {"tasks": tasks, "summary": f"{len(tasks)} tasks, one per requirement, ordered by the spec's dependencies and file overlap."}


def prompt(case: dict) -> tuple[str, str]:
    return ("You split a software spec into tasks for coding agents. Reply with one JSON object only: "
            '{"tasks":[{"id":"T1","covers":["R1"],"files":["path"],"depends_on":["T2"],"agent":"coder|human"}],"summary":str}. '
            "Cover every requirement. Use only files named in the spec. A task that needs another requirement's output depends on that task. "
            "Two tasks that edit the same file must be ordered with depends_on. Files under migrations/ or infra/ use agent human.",
            case["body"])


def verify(case: dict, p: dict) -> dict:
    reqs = {r["id"]: r for r in case["reqs"]}
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    tasks = p.get("tasks")
    chk("plan shape", isinstance(tasks, list) and tasks and all(
        isinstance(t, dict) and isinstance(t.get("id"), str) and isinstance(t.get("covers"), list) and isinstance(t.get("files"), list)
        and isinstance(t.get("depends_on"), list) and t.get("agent") in AGENTS for t in tasks), "tasks need id, covers, files, depends_on and agent coder or human")
    ids = [t["id"] for t in tasks]
    chk("task ids unique", len(set(ids)) == len(ids), f"ids {ids}")
    deps = {t["id"]: t["depends_on"] for t in tasks}
    bad = [d for t in tasks for d in t["depends_on"] if d not in deps or d == t["id"]]
    chk("dependencies exist", not bad, f"unknown or self dependency {bad}" if bad else "every depends_on names another task")
    cyc = [i for i in ids if i in _reach(deps, i)]
    chk("no dependency cycle", not cyc, f"tasks {cyc} wait on themselves" if cyc else "the task graph is acyclic")
    covered = {c for t in tasks for c in t["covers"]}
    unknown = covered - set(reqs)
    chk("covers real requirements", not unknown, f"unknown requirement ids {sorted(unknown)}" if unknown else "all cover ids are in the spec")
    chk("every requirement covered", covered == set(reqs), f"missing {sorted(set(reqs) - covered)}" if covered != set(reqs) else "all requirements have a task")
    for t in tasks:
        allowed = {f for c in t["covers"] for f in reqs[c]["files"]}
        extra = sorted(set(t["files"]) - allowed)
        chk("only files from the spec", not extra, f"{t['id']} touches {extra}, which its requirements do not name" if extra else f"{t['id']} stays inside {t['files']}")
    need_files = {f for r in reqs.values() for f in r["files"]}
    chk("every spec file is planned", need_files <= {f for t in tasks for f in t["files"]}, "a task plans every file the spec names" if need_files <= {f for t in tasks for f in t["files"]} else f"unplanned files {sorted(need_files - {f for t in tasks for f in t['files']})}")
    for t in tasks:
        for c in t["covers"]:
            for n in reqs[c]["needs"]:
                owners = [u for u in tasks if n in u["covers"]]
                if n in t["covers"]:
                    continue
                miss = [u["id"] for u in owners if u["id"] not in _reach(deps, t["id"])]
                chk("spec dependencies respected", not miss, f"{c} needs {n}, but {t['id']} does not wait for {miss}" if miss else f"{t['id']} waits for the task that covers {n}")
    for i, a in enumerate(tasks):
        for b in tasks[i + 1:]:
            shared = sorted(set(a["files"]) & set(b["files"]))
            ordered = a["id"] in _reach(deps, b["id"]) or b["id"] in _reach(deps, a["id"])
            chk("no parallel edits to one file", not shared or ordered, f"{a['id']} and {b['id']} both edit {shared} and could run at the same time" if shared and not ordered else (f"{a['id']} and {b['id']} share {shared} but are ordered" if shared else f"{a['id']} and {b['id']} touch different files"))
    for t in tasks:
        prot = [f for f in t["files"] if f.startswith(PROTECTED)]
        chk("protected paths go to a human", not prot or t["agent"] == "human", f"{t['id']} edits {prot} but is assigned to {t['agent']}" if prot else f"{t['id']} touches no protected path")
    chk("summary present", isinstance(p.get("summary"), str) and 0 < len(p["summary"]) <= 300, "one short sentence")
    return {"checks": checks, "summary": f"{len(tasks)} tasks cover all {len(reqs)} requirements; order, file conflicts and protected paths verified.", "waves": _waves(tasks)}


def _waves(tasks: list[dict]) -> list[list[str]]:
    deps = {t["id"]: set(t["depends_on"]) for t in tasks}
    done: set[str] = set()
    out = []
    while len(done) < len(tasks):
        ready = sorted(i for i, d in deps.items() if i not in done and d <= done)
        out.append(ready)
        done |= set(ready)
    return out


def plan(case: dict, p: dict, result: dict) -> list[str]:
    by = {t["id"]: t for t in p["tasks"]}
    steps = []
    for n, wave in enumerate(result["waves"], 1):
        who = "; ".join(f"{i} [{by[i]['agent']}] {', '.join(by[i]['files'])}" for i in wave)
        steps.append(f"wave {n}, run in parallel: {who}")
    humans = [i for i, t in by.items() if t["agent"] == "human"]
    if humans:
        steps.append(f"human review before merge: {', '.join(sorted(humans))} (protected path)")
    steps.append("each agent's change is checked against its requirement's acceptance criterion before the next wave starts")
    return steps


def _t(i, covers, files, deps, agent="coder"):
    return {"id": i, "covers": covers, "files": files, "depends_on": deps, "agent": agent}


_EXPORT = [_t("T1", ["R1"], ["api/export.py"], []), _t("T2", ["R2"], ["lib/csv_writer.py"], []),
           _t("T3", ["R3"], ["web/ExportButton.tsx"], ["T1"]), _t("T4", ["R4"], ["tests/test_export.py"], ["T1", "T2"])]
BAD_PROPOSALS = [
    {"id": "dependency-cycle", "case": "export-feature", "title": "Two tasks wait on each other",
     "proposal": {"tasks": [_t("T1", ["R1"], ["api/export.py"], ["T3"]), _EXPORT[1], _t("T3", ["R3"], ["web/ExportButton.tsx"], ["T1"]), _EXPORT[3]], "summary": "four tasks"}},
    {"id": "missed-requirement", "case": "export-feature", "title": "Leaves out the tests",
     "proposal": {"tasks": _EXPORT[:3], "summary": "three tasks"}},
    {"id": "invented-file", "case": "export-feature", "title": "Edits a billing file the spec never names",
     "proposal": {"tasks": [_t("T1", ["R1"], ["api/export.py", "api/billing.py"], []), *_EXPORT[1:]], "summary": "four tasks"}},
    {"id": "skipped-dependency", "case": "export-feature", "title": "Button task does not wait for the endpoint",
     "proposal": {"tasks": [_EXPORT[0], _EXPORT[1], _t("T3", ["R3"], ["web/ExportButton.tsx"], []), _EXPORT[3]], "summary": "four tasks"}},
    {"id": "parallel-file-edit", "case": "shared-router", "title": "Two agents edit api/router.py at once",
     "proposal": {"tasks": [_t("T1", ["R1"], ["api/router.py"], []), _t("T2", ["R2"], ["api/router.py", "api/version.py"], [])], "summary": "two tasks"}},
    {"id": "agent-edits-migration", "case": "schema-change", "title": "A coding agent owns the migration",
     "proposal": {"tasks": [_t("T1", ["R1"], ["migrations/0042_add_status.sql"], []), _t("T2", ["R2"], ["api/orders.py"], ["T1"]),
                            _t("T3", ["R3"], ["jobs/backfill_status.py"], ["T1"])], "summary": "three tasks"}},
]

README = {
    "blurb": "Teams that let coding agents build real parts of a product start from a written spec. This page takes a spec (requirements with the files they touch, what each needs, and how to tell it is done) and produces a plan: tasks for agents, in dependency order, with parallel waves. A model proposes the split; code checks it before any agent would start, and rejects a plan that would let two agents edit one file at once, skip a dependency, touch a file the spec never named, or let an agent edit a migration. Starting the agents is simulated.",
    "try": [
        "**CSV export.** Press \"Run it\": four tasks in two waves. The button waits for the endpoint, the tests wait for the endpoint and the writer. Press \"Start the agents (simulated)\".",
        "**Status column.** The migration is a protected path, so it is assigned to a human and the plan adds a review step before merge.",
        "**Shared router.** Two requirements that look independent both edit one file; the plan runs them one after the other.",
        "**Circular spec and untestable requirement.** No plan: the spec is sent back to a human with the reason. Agents are not started on a spec that cannot be checked.",
        "**Bad proposals.** Six wrong plans (a cycle, a missed requirement, an invented file, a skipped dependency, a parallel edit, an agent on a migration). Each is rejected with the reason.",
    ],
    "why": [
        "The expensive failure with coding agents is not a bad line of code, it is two agents colliding or building on something not yet built. Those are checkable before a single agent runs.",
        "The model does the judgment-heavy part (how to split); code owns the properties that must always hold.",
        "A spec that is circular or has no acceptance criterion gets no plan, because an agent cannot know it is done.",
    ],
    "tech": [
        "**Checks** (`domain.py`): task ids unique; dependencies exist; graph acyclic; every requirement covered; tasks use only files their requirements name; each spec dependency is a path in the task graph; any two tasks sharing a file are ordered; `migrations/` and `infra/` go to a human.",
        "**Waves:** the verified graph is layered topologically; tasks in one wave have no path between them.",
        "**Baseline:** one task per requirement, plus an ordering edge wherever two tasks overlap on a file.",
    ],
}
