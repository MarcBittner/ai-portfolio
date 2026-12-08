"""Screens, runs and the plan cache. Persistent screens are mirrored to SQLite."""
from __future__ import annotations

import copy
import json
import os
import sqlite3
import threading
import uuid

from desktop_sandbox import agent, world

MAX_SCREENS, MAX_RUNS, MAX_CACHE = 40, 200, 100
MODES = ("persistent", "disposable")


class NotFound(KeyError):
    pass


class Conflict(Exception):
    pass


class Service:
    def __init__(self, db_path: str | None = None):
        self.lock = threading.RLock()
        self.screens: dict[str, agent.Screen] = {}
        self.runs: dict[str, agent.Run] = {}
        self.cache: dict[tuple[str, str], dict] = {}
        self.db = sqlite3.connect(db_path or os.environ.get("DESKTOP_DB", ":memory:"), check_same_thread=False)
        self.db.execute("create table if not exists screens(id text primary key, workspace text, mode text,"
                        " variant text, state text, controller text)")
        for row in self.db.execute("select id, workspace, mode, variant, state, controller from screens"):
            self.screens[row[0]] = agent.Screen(row[0], row[1], row[2], row[3], json.loads(row[4]), row[5])

    def _save(self, s: agent.Screen) -> None:
        if s.mode == "persistent":
            self.db.execute("insert or replace into screens values(?,?,?,?,?,?)",
                            (s.id, s.workspace, s.mode, s.variant, json.dumps(s.state), s.controller))
            self.db.commit()

    def screen(self, sid: str) -> agent.Screen:
        try:
            return self.screens[sid]
        except KeyError:
            raise NotFound(sid) from None

    def create_screen(self, workspace: str, mode: str = "persistent", variant: str = "base") -> agent.Screen:
        if mode not in MODES or variant not in world.VARIANTS:
            raise ValueError("mode must be persistent|disposable, variant one of " + ", ".join(world.VARIANTS))
        with self.lock:
            while len(self.screens) >= MAX_SCREENS:
                oldest = next(iter(self.screens))
                self.destroy(oldest)
            s = agent.Screen(uuid.uuid4().hex[:10], workspace[:40] or "anon", mode, variant, world.new_state())
            self.screens[s.id] = s
            self._save(s)
            return s

    def destroy(self, sid: str) -> None:
        with self.lock:
            self.screen(sid)
            del self.screens[sid]
            self.db.execute("delete from screens where id=?", (sid,))
            self.db.commit()

    def restart(self, sid: str) -> agent.Screen:
        """Power-cycle: a persistent screen keeps its disk and session; a disposable one returns to the image."""
        with self.lock:
            s = self.screen(sid)
            if s.mode == "disposable":
                s.state = world.new_state()
            s.controller = "agent"
            s.state["focus"] = None
            self._save(s)
            return s

    def set_variant(self, sid: str, variant: str) -> agent.Screen:
        if variant not in world.VARIANTS:
            raise ValueError("unknown variant")
        with self.lock:
            s = self.screen(sid)
            s.variant = variant
            s.state["menu_open"] = False
            self._save(s)
            return s

    def set_controller(self, sid: str, who: str) -> agent.Screen:
        with self.lock:
            s = self.screen(sid)
            s.controller = who
            for r in self.runs.values():
                if r.screen is s and r.status in ("ready", "running", "paused"):
                    if who == "human":
                        r.status = "paused"
                        r._ev("pause", "human took over; agent paused")
                    else:
                        r.reperceive = True
                        r.status = "running"
                        r._ev("resume", "agent resumed; re-perceiving before the next step")
            self._save(s)
            return s

    def act(self, sid: str, action: dict, actor: str = "agent") -> dict:
        with self.lock:
            s = self.screen(sid)
            if actor == "agent" and s.controller == "human":
                raise Conflict("a human has control of this screen; agent input is refused")
            if actor == "human" and s.controller != "human":
                raise Conflict("take over the screen before sending human input")
            if action.get("type") not in ("click", "type"):
                raise ValueError("action type must be click or type")
            res = world.act(s.state, s.variant, action)
            for r in self.runs.values():
                if r.screen is s and actor == "human" and r.status == "paused":
                    r.reperceive = True
                    r._ev("human", f"human: {action['type']} -> {res['note']}")
            self._save(s)
            return res

    def start_run(self, sid: str, goal: str, use_llm: bool = False, use_cache: bool = True,
                  heal: bool = True, visitor: str = "") -> agent.Run:
        with self.lock:
            s = self.screen(sid)
            key = (s.workspace, goal.strip().lower())
            entry = self.cache.get(key) if use_cache else None
            if entry:
                steps = copy.deepcopy(entry["steps"])
                src = {"by": "cache", "tier": "offline", "label": f"recipe learned on '{entry['learned_on']}' layout"}
                run = agent.new_run(s, goal, steps, src, gid=entry["gid"], heal=heal, replay=True)
                entry["hits"] += 1
            else:
                steps, src, calls = agent.make_plan(goal, use_llm, visitor, s.variant)
                exact = goal.strip().lower() in {g["text"].lower() for g in agent.GOALS.values()}
                gid = agent.classify(goal) if src["by"] == "rules" or exact else None
                run = agent.new_run(s, goal, steps, src, gid=gid, heal=heal, llm_calls=calls)
            while len(self.runs) >= MAX_RUNS:
                del self.runs[next(iter(self.runs))]
            self.runs[run.id] = run
            run.entry_key = key
            return run

    def step_run(self, rid: str) -> agent.Run:
        with self.lock:
            try:
                run = self.runs[rid]
            except KeyError:
                raise NotFound(rid) from None
            run.step()
            self._save(run.screen)
            if run.status == "done" and not getattr(run, "learned", False):
                self._learn(run)
            return run

    def _learn(self, run: agent.Run) -> None:
        run.learned = True
        key = run.entry_key
        old = self.cache.get(key)
        steps = [s for s in copy.deepcopy(run.steps)]
        merged = {"steps": steps, "gid": run.gid, "learned_on": run.screen.variant,
                  "hits": old["hits"] if old else 0,
                  "repairs": (old["repairs"] if old else []) + run.repairs}
        if old and any(not s.get("xy") for s in steps if s["intent"] == "click"):
            for new, prev in zip(steps, old["steps"], strict=False):
                if not new.get("xy") and prev.get("xy"):
                    new["xy"] = prev["xy"]
        self.cache[key] = merged
        while len(self.cache) > MAX_CACHE:
            del self.cache[next(iter(self.cache))]

    def cache_view(self, workspace: str) -> list[dict]:
        return [{"goal": k[1], "steps": len(v["steps"]), "learned_on": v["learned_on"], "hits": v["hits"],
                 "repairs": v["repairs"]} for k, v in self.cache.items() if k[0] == workspace]

    def clear_cache(self, workspace: str) -> int:
        with self.lock:
            keys = [k for k in self.cache if k[0] == workspace]
            for k in keys:
                del self.cache[k]
            return len(keys)

    def screen_view(self, s: agent.Screen) -> dict:
        st = s.state
        return {"id": s.id, "mode": s.mode, "variant": s.variant, "controller": s.controller, "page": st["page"],
                "logged_in": st["session"], "files": sorted(st["files"]), "dirs": sorted(st["dirs"]),
                "a11y": [{k: v for k, v in n.items()} for n in world.nodes(st, s.variant) if n["role"] != "window"]}
