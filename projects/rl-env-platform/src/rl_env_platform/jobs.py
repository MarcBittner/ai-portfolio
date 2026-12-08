"""Job runner: one worker thread, retry on transient failure, idempotent by run key."""
from __future__ import annotations

import copy
import json
import queue
import sys
import threading
import time

from .envs import DOMAINS, domain_version
from .registry import Registry
from .trainer import DATASET_ID, PRESETS, digest, run_experiment

MAX_ATTEMPTS = 3
RETRY_DELAY = 0.3
MAX_EPISODES = 6000


class TransientError(Exception):
    pass


def resolve_config(spec: dict) -> dict:
    dom, preset = spec["domain"], spec["preset"]
    if dom not in DOMAINS:
        raise ValueError(f"unknown domain {dom!r}")
    if preset not in PRESETS[dom]:
        raise ValueError(f"unknown preset {preset!r} for {dom}")
    cfg = copy.deepcopy(PRESETS[dom][preset])
    ep = spec.get("episodes")
    if ep is not None:
        if not isinstance(ep, int) or not 1 <= ep <= MAX_EPISODES:
            raise ValueError(f"episodes must be an integer 1..{MAX_EPISODES}")
        cfg["episodes"] = ep
    return cfg


def run_key(spec: dict, cfg: dict) -> str:
    return digest({"d": spec["domain"], "c": cfg, "s": spec["seed"],
                   "v": domain_version(spec["domain"]), "ds": DATASET_ID})


class Platform:
    def __init__(self, registry: Registry | None = None):
        self.reg = registry or Registry()
        self.q: queue.Queue = queue.Queue()
        self.stats = {"succeeded": 0, "failed": 0, "retries": 0, "deduped": 0,
                      "seconds": 0.0, "summaries": {}}
        self._worker = None

    def start(self):
        if self._worker is None:
            self._worker = threading.Thread(target=self._loop, daemon=True, name="job-worker")
            self._worker.start()

    def submit(self, spec: dict) -> str:
        spec = {"seed": 7, **spec}
        if not isinstance(spec["seed"], int):
            raise ValueError("seed must be an integer")
        resolve_config(spec)
        jid = self.reg.add_job(spec)
        self.q.put(jid)
        return jid

    def drain(self):
        self.q.join()

    def _loop(self):
        while True:
            jid = self.q.get()
            try:
                self.execute(jid)
            finally:
                self.q.task_done()

    def execute(self, jid: str):
        job = self.reg.get_job(jid)
        spec = job["spec"]
        cfg = resolve_config(spec)
        self.reg.update_job(jid, state="running", started=time.time())
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self.reg.update_job(jid, attempts=attempt)
            try:
                run_id = self._attempt(jid, spec, cfg, attempt)
                self.reg.update_job(jid, state="succeeded", run_id=run_id, finished=time.time())
                self.stats["succeeded"] += 1
                return
            except TransientError as e:
                self.stats["retries"] += 1
                self.reg.log(jid, f"attempt {attempt} failed (transient): {e}; retrying")
                time.sleep(RETRY_DELAY * attempt)
            except Exception as e:
                self.reg.log(jid, f"attempt {attempt} failed: {e}")
                self.reg.update_job(jid, state="failed", error=str(e), finished=time.time())
                self.stats["failed"] += 1
                return
        self.reg.update_job(jid, state="failed", error="retries exhausted", finished=time.time())
        self.stats["failed"] += 1

    def _attempt(self, jid, spec, cfg, attempt) -> str:
        key = run_key(spec, cfg)
        existing = None if spec.get("force") else self.reg.run_by_key(key)
        if existing:
            self.stats["deduped"] += 1
            self.reg.log(jid, f"deduplicated: identical config, seed, env version and dataset "
                              f"-> {existing['id']}")
            return existing["id"]
        if spec.get("inject_failure") and attempt == 1:
            raise TransientError("injected worker fault (demo)")
        self.reg.log(jid, f"attempt {attempt}: training {spec['domain']}/{spec['preset']} "
                          f"{cfg['episodes']} episodes, seed {spec['seed']}")
        t0 = time.time()
        result = run_experiment(spec["domain"], cfg, spec["seed"])
        secs = round(time.time() - t0, 3)
        self.stats["seconds"] += secs
        if spec.get("force") and self.reg.run_by_key(key):
            key = f"{key}:{jid}"
        rid = self.reg.add_run(
            idem_key=key, domain=spec["domain"], preset=spec["preset"], seed=spec["seed"],
            domain_version=domain_version(spec["domain"]), trainer_rev=cfg["trainer_rev"],
            dataset_id=DATASET_ID, config=cfg, result=result, result_hash=digest(result),
            train_seconds=secs)
        self.reg.log(jid, f"registered {rid} in {secs}s")
        print(json.dumps({"event": "run_registered", "job": jid, "run": rid, "seconds": secs}),
              file=sys.stderr, flush=True)
        return rid

    def reproduce(self, rid: str) -> dict:
        run = self.reg.get_run(rid)
        if not run:
            raise KeyError(rid)
        again = run_experiment(run["domain"], run["config"], run["seed"])
        new = digest(again)
        return {"run": rid, "stored_hash": run["result_hash"], "rerun_hash": new,
                "match": new == run["result_hash"]}

    def preload(self):
        self.start()
        for preset in ("baseline", "tuned", "regressed"):
            self.submit({"domain": "gridworld", "preset": preset, "seed": 7})
        self.submit({"domain": "ticket-triage", "preset": "baseline", "seed": 7})
        self.drain()
