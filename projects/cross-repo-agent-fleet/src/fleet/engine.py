from __future__ import annotations

import itertools
import json
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fleet import agents, seed
from fleet.gitops import GitError, commit_all, git, init_repo
from fleet.reviewers import CHARTERS, REVIEWERS

MAX_REWORK = 2

E2E = r'''
import inspect, json, re, sqlite3, sys
from pathlib import Path
sdk, api, web = (Path(p) for p in sys.argv[1:4])
sys.path[:0] = [str(sdk), str(api)]
from app import queries, serializers
from orders_sdk.models import Order
db = sqlite3.connect(":memory:")
for m in sorted((api / "migrations").glob("*.sql")):
    db.executescript(m.read_text())
db.execute("INSERT INTO orders (id, tenant_id, product, qty_kg) VALUES (1, 'a', 'PVC resin', 500)")
db.execute(
    "INSERT INTO orders (id, tenant_id, product, qty_kg, lot_number) VALUES (2, 'b', 'Nitrile latex', 200, 'L-9')"
)
probes = []
def probe(name, ok, detail):
    probes.append({"probe": name, "ok": bool(ok), "detail": detail})
row = serializers.order_to_json(queries.list_orders(db, "a")[0])
probe("old row without a lot still reads", row.get("lotNumber") in (None,), f"lotNumber={row.get('lotNumber')!r}")
snake = {re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), k): v for k, v in row.items()}
fields = set(Order.from_dict(snake).to_dict())
probe("API JSON maps onto the SDK model", set(snake) == fields, f"api={sorted(snake)} sdk={sorted(fields)}")
ts = set(re.findall(r"^\s+(\w+):", (web / "src/types.ts").read_text(), re.M))
probe("web type names every API key", set(row) == ts, f"api={sorted(row)} web={sorted(ts)}")
params = list(inspect.signature(queries.find_by_lot).parameters)
if "tenant_id" in params:
    hit = queries.find_by_lot(db, "a", "L-9")
else:
    hit = queries.find_by_lot(db, "L-9")
probe("tenant a cannot find tenant b's lot", not hit, f"find_by_lot{tuple(params[1:])} returned {len(hit)} row(s)")
print(json.dumps(probes))
'''


def _ms(t0: float) -> int:
    return int((time.monotonic() - t0) * 1000)


def _py(cwd: Path, *args: str, env: dict | None = None) -> tuple[bool, str]:
    p = subprocess.run([sys.executable, "-B", *args], cwd=cwd, capture_output=True, text=True, timeout=30, env=env)
    return p.returncode == 0, (p.stdout + p.stderr).strip().splitlines()[-1] if (p.stdout + p.stderr).strip() else ""


class Run:
    def __init__(self, plan: str, seed_defects: bool, review: bool, force: bool):
        self.plan, self.seed_defects, self.review, self.force = plan, seed_defects, review, force
        self.t0 = time.monotonic()
        self.events: list[dict] = []
        self.tasks: dict[str, dict] = {}
        self.rounds: list[dict] = []
        self.status = "running"
        self.reason = ""
        self.reconcile: dict = {}
        self.gates: list[dict] = []
        self.baseline: dict[str, str] = {}
        self.merged: dict[str, list[str]] = {}

    def ev(self, what: str) -> None:
        self.events.append({"t_ms": _ms(self.t0), "what": what})

    def record(self) -> dict:
        return {
            "plan": self.plan, "seed_defects": self.seed_defects, "review": self.review, "force": self.force,
            "change": seed.CHANGE, "status": self.status, "reason": self.reason, "baseline": self.baseline,
            "tasks": self.tasks, "rounds": self.rounds, "reconcile": self.reconcile, "gates": self.gates,
            "merged": self.merged, "events": self.events, "total_ms": _ms(self.t0),
        }


def _overlaps(names: list[str]) -> list[dict]:
    out = []
    for a, b in itertools.combinations(names, 2):
        ta, tb = agents.TASKS[a], agents.TASKS[b]
        if ta["repo"] == tb["repo"]:
            shared = sorted(set(ta["owns"]) & set(tb["owns"]))
            if shared:
                out.append({"a": a, "b": b, "repo": ta["repo"], "files": shared})
    return out


def _work(run: Run, base: Path, repos: dict[str, Path], name: str, feedback: list[dict]) -> None:
    t = run.tasks[name]
    started = _ms(run.t0)
    wt = Path(t["_wt"])
    if not wt.exists():
        git(repos[t["repo"]], "worktree", "add", "-q", "-b", f"task/{name}", str(wt), "main")
    note = agents.run_agent(name, wt, t["_state"], feedback)
    ok, out = _py(wt, "check.py")
    sha = commit_all(wt, f"{name}: {note}")
    t["attempts"].append({"note": note, "check_ok": ok, "check": out, "commit": sha,
                          "start_ms": started, "end_ms": _ms(run.t0)})
    t["status"] = "checked" if ok else "check failed"


def _review_round(run: Run, trees: dict[str, Path], n: int) -> list[dict]:
    started = _ms(run.t0)
    with ThreadPoolExecutor(len(REVIEWERS)) as pool:
        futs = {k: pool.submit(fn, trees) for k, fn in REVIEWERS.items()}
        results = {k: f.result() for k, f in futs.items()}
    findings = [f for k in REVIEWERS for f in results[k][0]]
    run.rounds.append({
        "round": n, "start_ms": started, "end_ms": _ms(run.t0), "findings": findings,
        "reviewers": [{"name": k, "charter": CHARTERS[k], "read": results[k][1], "findings": len(results[k][0])}
                      for k in REVIEWERS],
    })
    run.ev(f"review round {n}: {len(findings)} finding(s) from {len(REVIEWERS)} reviewers in parallel")
    return findings


def _diff(repo: Path, name: str) -> str:
    return git(repo, "diff", "main", f"task/{name}", "--", ".", ":(exclude)check.py")[:3500]


def _reconcile(run: Run, base: Path, repos: dict[str, Path], names: list[str]) -> bool:
    conflicts = []
    for repo_name, repo in repos.items():
        git(repo, "branch", "integration", "main")
        wt = base / "integration" / repo_name
        git(repo, "worktree", "add", "-q", str(wt), "integration")
        run.merged[repo_name] = []
        for n in names:
            if agents.TASKS[n]["repo"] != repo_name:
                continue
            p = git(wt, "merge", "--no-ff", "-m", f"merge task/{n}", f"task/{n}", check=False)
            if "CONFLICT" in p:
                files = git(wt, "diff", "--name-only", "--diff-filter=U").split()
                hunk = (wt / files[0]).read_text(errors="replace")[:700] if files else ""
                git(wt, "merge", "--abort", check=False)
                conflicts.append({"repo": repo_name, "task": n, "files": files, "markers": hunk})
                break
            run.merged[repo_name].append(n)
    run.reconcile = {"conflicts": conflicts, "merged": run.merged}
    return not conflicts


def _gates(run: Run, base: Path, repos: dict[str, Path]) -> bool:
    ok_all = True
    for name in repos:
        ok, out = _py(base / "integration" / name, "check.py")
        run.gates.append({"gate": f"{name} check on merged tree", "ok": ok, "detail": out})
        ok_all &= ok
    sdk, api, web = (base / "integration" / n for n in ("sdk", "api", "web"))
    ok, out = _py(base, "-c", E2E, str(sdk), str(api), str(web))
    try:
        probes = json.loads(out)
    except json.JSONDecodeError:
        probes = [{"probe": "cross-repo run", "ok": False, "detail": out[-200:]}]
    for p in probes:
        run.gates.append({"gate": "cross-repo: " + p["probe"], "ok": p["ok"], "detail": p["detail"]})
        ok_all &= p["ok"]
    return ok_all


def execute(plan: str = "disjoint", seed_defects: bool = True, review: bool = True, force: bool = False) -> dict:
    if plan not in agents.PLANS:
        raise ValueError(f"unknown plan {plan}")
    run = Run(plan, seed_defects, review, force)
    base = Path(tempfile.mkdtemp(prefix="fleet-"))
    try:
        repos = {name: base / "repos" / name for name in seed.REPOS}
        for name, files in seed.REPOS.items():
            run.baseline[name] = init_repo(repos[name], files)
        run.ev("4 repositories at baseline: " + ", ".join(f"{k}@{v}" for k, v in run.baseline.items()))
        names = agents.PLANS[plan]
        overlaps = _overlaps(names)
        run.ev(f"plan '{plan}': {len(names)} tasks, {len(overlaps)} overlap(s) in the files they own")
        run.reconcile = {"overlaps": overlaps}
        if overlaps and not force:
            run.status, run.reason = "refused", "two tasks own the same file; nothing was started"
            return run.record()
        for n in names:
            t = agents.TASKS[n]
            run.tasks[n] = {"repo": t["repo"], "owns": t["owns"], "goal": t["goal"], "attempts": [], "status": "queued",
                            "branch": f"task/{n}", "_wt": str(base / "wt" / n),
                            "_state": agents.initial_state(n, seed_defects)}
        with ThreadPoolExecutor(len(names)) as pool:
            list(pool.map(lambda n: _work(run, base, repos, n, []), names))
        run.ev(f"{len(names)} agents finished in parallel, each in its own worktree")
        trees: dict[str, Path] = {}
        for n in names:
            trees.setdefault(run.tasks[n]["repo"], Path(run.tasks[n]["_wt"]))
        findings = _review_round(run, trees, 1) if review else []
        if not review:
            run.ev("review skipped")
        for rnd in range(MAX_REWORK):
            if not findings:
                break
            owners = sorted({f["task"] for f in findings})
            by_task = {n: [f for f in findings if f["task"] == n] for n in owners}
            with ThreadPoolExecutor(len(owners)) as pool:
                list(pool.map(lambda n, bt=by_task: _work(run, base, repos, n, bt[n]), owners))
            run.ev(f"rework: {', '.join(owners)} fixed against the findings and re-checked")
            findings = _review_round(run, trees, rnd + 2)
        if findings:
            run.status = "blocked"
            run.reason = f"{len(findings)} finding(s) still open after {MAX_REWORK} rework rounds"
            return run.record()
        for n in names:
            run.tasks[n]["diff"] = _diff(repos[run.tasks[n]["repo"]], n)
        merged_ok = _reconcile(run, base, repos, names)
        if not merged_ok:
            c = run.reconcile["conflicts"][0]
            run.status = "conflict"
            run.reason = f"merge conflict in {c['repo']}: {', '.join(c['files'])}; main untouched"
            run.ev(run.reason)
            return run.record()
        run.ev("all task branches merged into integration")
        if not _gates(run, base, repos):
            bad = [g["gate"] for g in run.gates if not g["ok"]]
            run.status, run.reason = "held", "gate failed: " + "; ".join(bad) + ". main untouched"
            run.ev(run.reason)
            return run.record()
        for repo in repos.values():
            git(repo, "checkout", "-q", "main")
            git(repo, "merge", "--ff-only", "-q", "integration")
        run.reconcile["main"] = {n: git(r, "log", "--oneline", "-8").strip().splitlines() for n, r in repos.items()}
        run.status, run.reason = "merged", "every gate passed; main fast-forwarded in all four repositories"
        run.ev(run.reason)
        return run.record()
    except GitError as e:
        run.status, run.reason = "error", str(e)[:300]
        return run.record()
    finally:
        shutil.rmtree(base, ignore_errors=True)
        for t in run.tasks.values():
            t.pop("_wt", None)
            t.pop("_state", None)
