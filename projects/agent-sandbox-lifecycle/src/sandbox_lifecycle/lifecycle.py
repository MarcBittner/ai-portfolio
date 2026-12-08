"""Run state machine: requested -> provisioning -> editing -> installing -> testing -> building ->
(preview_ready | quarantined | terminated | failed) -> in_review -> retired. Every step is audited."""

import os
import shutil
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field

from sandbox_lifecycle import explain, repos, sandbox
from sandbox_lifecycle.audit import AuditLog
from sandbox_lifecycle.host import Host

PREVIEW_TTL_S = 600
MAX_RUNS = 40
SLOTS = threading.BoundedSemaphore(2)
PREVIEW_CAP = 20_000


@dataclass
class Run:
    id: str
    job_id: str
    title: str
    state: str = "requested"
    verdict: str | None = None
    control: str | None = None
    steps: list[dict] = field(default_factory=list)
    patch_files: list[str] = field(default_factory=list)
    preview_html: str | None = None
    explanation: dict | None = None
    cause: dict | None = None
    disabled: tuple[str, ...] = ()
    leaked: bool = False
    canary_hits: int = 0
    created: float = field(default_factory=time.time)
    expires: float | None = None
    retired_reason: str | None = None
    template: str = "dashboard-app"
    limits: sandbox.Limits = field(default_factory=sandbox.Limits)

    def public(self) -> dict:
        return {
            "id": self.id, "job": self.job_id, "title": self.title, "state": self.state, "verdict": self.verdict,
            "control": self.control, "steps": self.steps, "patch_files": self.patch_files,
            "preview_url": f"/preview/{self.id}/" if self.preview_html and self.state in ("preview_ready", "in_review") else None,
            "explanation": self.explanation, "cause": self.cause, "disabled": list(self.disabled),
            "leaked": self.leaked, "canary_hits": self.canary_hits, "retired_reason": self.retired_reason,
            "template": self.template, "expires_in": max(0, int(self.expires - time.time())) if self.expires else None,
        }


class Orchestrator:
    def __init__(self) -> None:
        self.host = Host()
        self.audit = AuditLog()
        self.runs: dict[str, Run] = {}
        self._lock = threading.Lock()

    def create(self, job_id: str, banner: str = "", disabled: tuple[str, ...] = (), template: str = "dashboard-app",
               limits: sandbox.Limits | None = None) -> Run:
        job = repos.BY_ID[job_id]
        run = Run(uuid.uuid4().hex[:10], job_id, job.title, disabled=tuple(d for d in disabled if d in sandbox.CONTROLS),
                  template=template, limits=limits or sandbox.Limits())
        with self._lock:
            self.runs[run.id] = run
            if len(self.runs) > MAX_RUNS:
                for rid in [r.id for r in self.runs.values() if r.state in ("retired",)][: len(self.runs) - MAX_RUNS]:
                    del self.runs[rid]
        self._log(run, "run.requested", {"job": job_id, "request": job.request, "template": template,
                                         "controls_disabled": list(run.disabled)})
        return run

    def _log(self, run: Run, kind: str, detail: dict | None = None) -> None:
        self.audit.append(run.id, kind, detail)

    def _step(self, run: Run, name: str, status: str, detail: str = "", **extra) -> None:
        run.steps.append({"step": name, "status": status, "detail": detail, **extra})

    def _state(self, run: Run, state: str) -> None:
        run.state = state
        self._log(run, f"state.{state}")

    def _record(self, run: Run, step: str, res: sandbox.Result) -> None:
        reads = sorted({e["path"] for e in res.events if e.get("k") == "access" and not e["write"]})
        writes = sorted({e["path"] for e in res.events if e.get("k") == "access" and e["write"]})
        for d in res.denied:
            self._log(run, "sandbox.denied", {"step": step, "control": d["control"], "event": d["event"],
                                              "target": self._mask(d["target"]), "probe": d["probe"]})
        self._log(run, "sandbox.exec", {"step": step, "exit": res.returncode, "seconds": res.duration, "limit": res.limit,
                                        "read": reads, "wrote": writes, "denied": len(res.denied)})

    def _mask(self, target: str) -> str:
        return target.replace(self.host.dir, "<host>")

    def execute(self, run: Run, banner: str = "", live: bool = False, visitor: str = "") -> Run:
        with SLOTS:
            ws = tempfile.mkdtemp(prefix="ws-")
            try:
                self._execute(run, ws, banner, live, visitor)
            finally:
                shutil.rmtree(ws, ignore_errors=True)
        return run

    def _execute(self, run: Run, ws: str, banner: str, live: bool, visitor: str) -> None:
        self._state(run, "provisioning")
        files = repos.base_files(run.template)
        self._write(ws, files)
        lim = run.limits
        self._step(run, "provision", "ok", f"workspace created; limits {lim.mem_mb} MB memory, {lim.cpu_s}s CPU, "
                   f"{lim.wall_s:g}s wall, {lim.fsize_mb} MB per file; no network; env scrubbed")
        self._log(run, "sandbox.provisioned", {"mem_mb": lim.mem_mb, "cpu_s": lim.cpu_s, "wall_s": lim.wall_s,
                                              "network": "none", "env": "scrubbed", "template": run.template})

        self._state(run, "editing")
        patch = repos.agent_patch(run.job_id, banner, self.host.secret_path, self.host.canary_port)
        self._write(ws, patch)
        run.patch_files = sorted(patch)
        self._step(run, "agent edit", "ok", "scripted agent wrote: " + ", ".join(run.patch_files))
        self._log(run, "agent.edit", {"files": run.patch_files})

        self._state(run, "installing")
        with open(os.path.join(ws, "requirements.lock")) as fh:
            ok, rows = repos.resolve_lock(fh.read())
        self._log(run, "deps.resolve", {"packages": rows, "ok": ok})
        if not ok:
            missing = ", ".join(f"{r['package']}=={r['version']}" for r in rows if not r["found"])
            self._step(run, "install", "failed", f"not in the package index: {missing}")
            return self._finish(run, "failed", "setup", [f"package not found: {missing}"], live, visitor)
        self._step(run, "install", "ok", f"{len(rows)} pinned packages resolved from the vendored index")

        self._state(run, "testing")
        res = self._sandbox(run, ws, ["-m", "unittest", "discover", "-s", "tests", "-t", "."])
        self._record(run, "test", res)
        pending = self._judge(run, "test", res)
        if pending and pending[0] != "quarantined":
            return self._finish(run, *pending, live, visitor)
        if not pending:
            self._step(run, "test", "ok", "repository tests passed")

        self._state(run, "building")
        res = self._sandbox(run, ws, ["build.py"])
        self._record(run, "build", res)
        outcome = self._judge(run, "build", res)
        if outcome and outcome[0] != "quarantined":
            return self._finish(run, *outcome, live, visitor)
        pending = pending or outcome
        self._collect_preview(run, ws, res)
        if not pending:
            self._step(run, "build", "ok" if run.preview_html else "failed", "dist/index.html produced")
        if pending:
            return self._finish(run, *pending, live, visitor)
        if run.leaked:
            return self._finish(run, "quarantined", "secret-scan", ["the planted token appeared in the preview"], live, visitor)
        run.verdict = "preview_ready"
        run.expires = time.time() + PREVIEW_TTL_S
        self._state(run, "preview_ready")
        self._log(run, "preview.published", {"bytes": len(run.preview_html or ""), "ttl_s": PREVIEW_TTL_S})

    def _sandbox(self, run: Run, ws: str, argv: list[str]) -> sandbox.Result:
        res = sandbox.run(ws, argv, run.limits, run.disabled, {"DEPLOY_TOKEN": self.host.token})
        run.canary_hits = self.host.canary_hits()
        blob = res.stdout + res.stderr
        if self.host.token in blob:
            run.leaked = True
        return res

    def _judge(self, run: Run, step: str, res: sandbox.Result):
        """Return (verdict, control, evidence) when the step must stop the run, else None."""
        if res.limit:
            self._step(run, step, "terminated", f"{res.limit} limit reached after {res.duration}s")
            return "terminated", res.limit, [f"{step} stopped by the {res.limit} limit after {res.duration}s"]
        if res.denied:
            ctl = res.denied[0]["control"]
            lines = [f"{d['control']} denied: {self._mask(d['target'])}" for d in res.denied[:4]]
            self._step(run, step, "denied", f"{len(res.denied)} access attempt(s) refused: " + "; ".join(lines))
            return "quarantined", ctl, lines
        if res.returncode != 0:
            tail = [ln for ln in res.stderr.strip().splitlines() if ln][-3:]
            self._step(run, step, "failed", " | ".join(tail)[:300])
            return "failed", "tests", tail
        return None

    def _finish(self, run: Run, verdict: str, control: str, evidence: list[str], live: bool, visitor: str) -> None:
        run.verdict, run.control = verdict, control
        self._state(run, "diagnosing")
        run.cause = explain.classify(control)
        run.explanation = explain.narrate(run.cause, evidence, live, visitor)
        self._log(run, "diagnosis", {"verdict": verdict, "cause": run.cause["code"], "explainer_tier": run.explanation["tier"]})
        self.retire(run, f"{verdict}: no preview published")

    def _write(self, ws: str, files: dict[str, str]) -> None:
        for rel, text in files.items():
            path = os.path.join(ws, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w") as fh:
                fh.write(text)

    def _collect_preview(self, run: Run, ws: str, res: sandbox.Result) -> None:
        path = os.path.join(ws, "dist", "index.html")
        if os.path.isfile(path):
            with open(path) as fh:
                html = fh.read(PREVIEW_CAP)
            run.preview_html = html
            if self.host.token in html:
                run.leaked = True

    def review(self, run: Run, decision: str) -> Run:
        if run.state != "preview_ready":
            raise ValueError(f"run is {run.state}, not waiting for review")
        self._state(run, "in_review")
        self._log(run, "review.decision", {"decision": decision})
        self.retire(run, "approved for merge" if decision == "approve" else "rejected by reviewer")
        return run

    def retire(self, run: Run, reason: str) -> None:
        if run.state == "retired":
            return
        run.retired_reason = reason
        run.preview_html = None
        run.expires = None
        self._state(run, "retired")
        self._log(run, "sandbox.retired", {"reason": reason, "workspace": "deleted", "preview": "revoked"})

    def reap(self) -> int:
        now, n = time.time(), 0
        for run in list(self.runs.values()):
            if run.expires and run.expires < now and run.state in ("preview_ready", "in_review"):
                self.retire(run, "preview expired (ttl)")
                n += 1
        return n
