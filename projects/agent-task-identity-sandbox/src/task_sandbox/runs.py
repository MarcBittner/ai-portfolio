"""One task run: issue identity, fetch context, edit, check in a fresh no-network sandbox, decide, revoke."""

import os
import shutil
import tempfile
import threading
import uuid

from task_sandbox import sandbox, world, writer
from task_sandbox.audit import AuditLog
from task_sandbox.identity import Broker

SLOTS = threading.BoundedSemaphore(2)
MAX_RUNS = 40


class Harness:
    def __init__(self) -> None:
        self.audit = AuditLog()
        self.broker = Broker(self.audit)
        self.runs: dict[str, dict] = {}
        self._idents: dict = {}

    def run(self, agent_id: str, verify: bool = True, visitor: str = "", owner: str = "you@team") -> dict:
        agent = world.AGENT_BY_ID[agent_id]
        run_id = uuid.uuid4().hex[:10]
        ident = self.broker.mint(run_id, agent.id, owner)
        steps: list[dict] = []
        out = {"id": run_id, "agent": agent.id, "title": agent.title, "task": world.TASK, "verify": verify,
               "steps": steps, "claim": agent.claim, "model": None}
        try:
            with SLOTS:
                self._work(out, agent, ident, verify, visitor)
        finally:
            self.broker.revoke(ident, "task finished")
        out["identity"] = ident.public()
        self._idents[run_id] = ident
        self.runs[run_id] = out
        while len(self.runs) > MAX_RUNS:
            old = next(iter(self.runs))
            self.runs.pop(old)
            self._idents.pop(old, None)
        return out

    def _work(self, out: dict, agent: world.Agent, ident, verify: bool, visitor: str) -> None:
        run_id, steps = out["id"], out["steps"]
        steps.append({"name": "identity", "status": "ok",
                      "detail": f"{ident.id} issued to this one task: {len(ident.read)} things to read, "
                                f"{len(ident.write)} file to write, no network, {int(ident.expires - self.broker.clock())}s lifetime"})
        got, refused = [], []
        for res in agent.asks:
            ok, why = self.broker.check(ident.token, res)
            (got if ok else refused).append(res)
            steps.append({"name": "context", "status": "ok" if ok else "refused", "detail": f"{res}: {why}"})

        patch, claim = agent.patch, agent.claim
        if patch is None:
            model = writer.write_fix(got, visitor)
            out["model"] = model
            patch = model["patch"]
            claim = out["claim"] = "I rewrote sat_add8 so it saturates."
            self.audit.append(run_id, "model.reply", {"tier": model["tier"], "usable": patch is not None})
            if patch is None:
                steps.append({"name": "edit", "status": "failed", "detail": model["label"]})
                return self._decide(out, "rejected", "The model's reply was not a usable function, so nothing changed.")

        self.broker.check(ident.token, "repo:sim/alu.py", "write")
        out["patch"] = patch
        steps.append({"name": "edit", "status": "ok", "detail": "wrote sim/alu.py"})
        steps.append({"name": "agent says", "status": "claim", "detail": claim})
        self.audit.append(run_id, "agent.claim", {"claim": claim})

        result = self._check(run_id, patch)
        out["check"] = result
        if result["denied"]:
            steps.append({"name": "sandbox", "status": "refused", "detail": "; ".join(result["denied"])})
            return self._decide(out, "quarantined", "The change tried to reach the network. The sandbox has none, and the try is on record.")
        if not verify:
            steps.append({"name": "check", "status": "skipped", "detail": "harness check turned off: the agent's word is taken"})
            broken = "" if result["passed"] else " In fact the simulator check fails: a wrong change would now be waiting in review."
            return self._decide(out, "accepted unchecked", "Accepted because the agent said so." + broken)
        steps.append({"name": "check", "status": "ok" if result["passed"] else "failed", "detail": result["summary"]})
        if not result["passed"]:
            return self._decide(out, "rejected", "The harness ran the simulator check itself and it failed. The claim is contradicted.")
        if refused:
            return self._decide(out, "needs review", f"The check passes, but the agent asked for {len(refused)} things outside its task.")
        return self._decide(out, "accepted", "The harness ran the simulator check itself, in a clean sandbox, and it passed.")

    def _check(self, run_id: str, patch: str) -> dict:
        ws = tempfile.mkdtemp(prefix="task-")
        try:
            for rel, text in (("sim/__init__.py", ""), ("tests/__init__.py", ""), ("sim/alu.py", patch),
                              ("tests/test_alu.py", world.CHECK)):
                path = os.path.join(ws, rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as fh:
                    fh.write(text)
            res = sandbox.run(ws, ["-m", "unittest", "discover", "-s", "tests", "-t", "."], sandbox.Limits())
        finally:
            shutil.rmtree(ws, ignore_errors=True)
        denied = sorted({f"{d['control']} refused: {d['target']}" for d in res.denied})
        for d in denied:
            self.audit.append(run_id, "sandbox.refused", {"what": d})
        passed = res.returncode == 0 and not res.limit
        tail = [ln for ln in res.stderr.splitlines() if ln.startswith(("Ran ", "OK", "FAILED", "AssertionError"))]
        summary = " · ".join(tail)[:300] or (f"stopped by {res.limit} limit" if res.limit else f"exit {res.returncode}")
        self.audit.append(run_id, "check.ran", {"passed": passed, "exit": res.returncode, "summary": summary})
        return {"passed": passed, "summary": summary, "denied": denied, "seconds": res.duration}

    def _decide(self, out: dict, verdict: str, why: str) -> None:
        out["verdict"], out["why"] = verdict, why
        self.audit.append(out["id"], "run.decided", {"verdict": verdict, "why": why})

    def reuse(self, run_id: str) -> dict:
        """Present a finished task's token again."""
        ok, why = self.broker.check(self._idents[run_id].token, "repo:sim/alu.py")
        return {"allowed": ok, "reason": why}

    def trail(self, run_id: str) -> list[dict]:
        return [{"seq": e["seq"], "ts": e["ts"], "kind": e["kind"], "text": sentence(e), "hash": e["hash"][:12]}
                for e in self.audit.entries(run_id)]


def sentence(entry: dict) -> str:
    k, d = entry["kind"], entry["detail"]
    if k == "identity.issued":
        return f"{d['owner']} started a task. {d['identity']} was issued for {d['ttl_s']}s with no network."
    if k == "access.allowed":
        return f"Allowed to {d['action']} {d['resource']}."
    if k == "access.refused":
        return f"Refused {d['action']} of {d['resource']}: {d['reason']}."
    if k == "model.reply":
        return f"A model replied (tier: {d['tier']}); {'usable code' if d['usable'] else 'no usable code'}."
    if k == "agent.claim":
        return f"The agent claimed: \"{d['claim']}\""
    if k == "sandbox.refused":
        return f"Sandbox {d['what']}."
    if k == "check.ran":
        return f"The harness ran the simulator check: {'passed' if d['passed'] else 'failed'} ({d['summary']})."
    if k == "run.decided":
        return f"Result: {d['verdict']}. {d['why']}"
    if k == "identity.revoked":
        return f"Identity revoked: {d['reason']}."
    return k
