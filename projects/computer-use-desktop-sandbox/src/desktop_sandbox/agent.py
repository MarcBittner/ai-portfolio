"""Planner, grounding, healing and the step-wise run engine.

Perception is the accessibility tree; coordinates come from the recorded
recipe. A run is advanced one step per call so a human can take over between
steps. Code verifies every step against its `expect`; the LLM only proposes the plan.
"""
from __future__ import annotations

import copy
import json
import re
import uuid
from dataclasses import dataclass, field

from desktop_sandbox import llm, world

HOME = world.HOME
DL = f"{HOME}/Downloads/report.csv"
LOGIN = [
    {"intent": "click", "target": "Username", "role": "textbox", "when": {"page": "login"}, "expect": {"focus": "user"}},
    {"intent": "type", "text": "demo", "when": {"page": "login"}, "expect": {"field": "user", "equals": "demo"}},
    {"intent": "click", "target": "Password", "role": "textbox", "when": {"page": "login"}, "expect": {"focus": "pass"}},
    {"intent": "type", "text": "demo", "when": {"page": "login"}, "expect": {"field": "pass", "equals": "demo"}},
    {"intent": "click", "target": "Sign in", "role": "button", "when": {"page": "login"}, "expect": {"page": "dashboard"}},
]
EXPORT = [{"intent": "click", "target": "Export report", "role": "button", "expect": {"file": DL}}]
TERM = {"intent": "click", "target": "Terminal", "role": "terminal", "expect": {"focus": "term"}}

GOALS = {
    "download_report": {
        "text": "Sign in to LedgerDesk and download the monthly report",
        "steps": LOGIN + EXPORT,
        "check": lambda s: DL in s["files"],
    },
    "file_report": {
        "text": "Download the monthly report and file it as ~/reports/q3.csv",
        "steps": LOGIN + EXPORT + [
            TERM,
            {"intent": "type", "text": "mkdir -p ~/reports", "submit": True, "expect": {"dir": f"{HOME}/reports"}},
            {"intent": "type", "text": "mv ~/Downloads/report.csv ~/reports/q3.csv", "submit": True,
             "expect": {"file": f"{HOME}/reports/q3.csv"}},
        ],
        "check": lambda s: f"{HOME}/reports/q3.csv" in s["files"] and DL not in s["files"],
    },
    "count_rows": {
        "text": "Download the monthly report and count its lines in the terminal",
        "steps": LOGIN + EXPORT + [
            TERM,
            {"intent": "type", "text": "wc -l ~/Downloads/report.csv", "submit": True, "expect": {"out_contains": "6 "}},
        ],
        "check": lambda s: any(line.startswith("6 ") for line in s["term"]),
    },
}

EXPECT_KEYS = {"page", "focus", "field", "equals", "file", "dir", "out_contains"}
ROLES = {"button", "textbox", "link", "menuitem", "terminal"}
ACTION_ROLES = {"button", "menuitem", "link"}

SYNONYMS = {"user": "ident", "username": "ident", "account": "ident", "email": "ident", "login": "auth",
            "signin": "auth", "password": "secret", "passcode": "secret", "pass": "secret",
            "download": "export", "save": "export", "reports": "report"}
STOP = {"name", "the", "a", "in", "or"}


def canon(label: str) -> set[str]:
    s = re.sub(r"sign in|log in", "signin", label.lower())
    toks = re.findall(r"[a-z0-9]+", s)
    return {SYNONYMS.get(t, t) for t in toks if t not in STOP}


def similarity(a: str, b: str) -> float:
    x, y = canon(a), canon(b)
    return len(x & y) / len(x | y) if x and y else 0.0


def classify(goal: str) -> str | None:
    g = goal.lower()
    for gid, spec in GOALS.items():
        if g.strip() == spec["text"].lower():
            return gid
    if re.search(r"\b(count|rows|lines|wc)\b", g):
        return "count_rows"
    if re.search(r"\b(move|file it|q3|reports/)", g):
        return "file_report"
    if re.search(r"\b(download|export|report)\b", g):
        return "download_report"
    return None


def validate_plan(raw) -> list[dict]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= 14:
        raise ValueError("plan must be a list of 1-14 steps")
    steps = []
    for st in raw:
        if not isinstance(st, dict) or st.get("intent") not in ("click", "type"):
            raise ValueError("step intent must be click or type")
        step = {"intent": st["intent"]}
        if st["intent"] == "click":
            tgt = str(st.get("target", ""))[:40]
            if not tgt:
                raise ValueError("click step needs a target")
            step["target"] = tgt
            step["role"] = st.get("role") if st.get("role") in ROLES else "button"
        else:
            step["text"] = str(st.get("text", ""))[:120]
            step["submit"] = bool(st.get("submit"))
        exp = st.get("expect")
        if isinstance(exp, dict):
            step["expect"] = {k: str(v)[:120] for k, v in exp.items() if k in EXPECT_KEYS}
        when = st.get("when")
        if isinstance(when, dict) and set(when) <= {"page"}:
            step["when"] = when
        steps.append(step)
    return steps


PLAN_SYSTEM = (
    "You plan UI actions for a desktop agent. Reply with ONLY a JSON array of steps, no prose. "
    'Step shapes: {"intent":"click","target":"<visible name>","role":"button|textbox|terminal","expect":{...}} and '
    '{"intent":"type","text":"...","submit":true|false,"expect":{...}}. '
    "expect keys: page (login|dashboard), focus (user|pass|term), field+equals (user|pass), file, dir, out_contains. "
    'Steps that only apply on the login page carry "when":{"page":"login"}.'
)
PLAN_FACTS = (
    "App LedgerDesk. Login page: textbox Username, textbox Password, button Sign in (credentials demo / demo). "
    "Dashboard: button Export report saves ~/Downloads/report.csv. Terminal window: click Terminal, then type "
    "shell commands with submit true (allowed: ls, mkdir -p, mv, cp, wc -l, cat, head). Home is ~ = /home/agent."
)


def plan_with_llm(goal: str, visitor: str) -> tuple[list[dict], dict]:
    text, tier, label = llm.chat(PLAN_SYSTEM, f"{PLAN_FACTS}\nGoal: {goal}\nJSON array:", visitor)
    if tier == "offline":
        raise llm.GatewayError("the gateway answered with its offline text; no model was reachable")
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise ValueError("no JSON array in reply")
    return validate_plan(json.loads(m.group(0))), {"by": "llm", "tier": tier, "label": label}


def make_plan(goal: str, use_llm: bool, visitor: str = "", variant: str = "base") -> tuple[list[dict], dict, int]:
    """Returns (steps, source, llm_calls). An LLM plan is used only if it passes a dry run."""
    note, calls = "", 0
    if use_llm and llm.configured():
        try:
            steps, src = plan_with_llm(goal, visitor)
            calls = 1
            bad = dry_run(steps, variant, goal)
            if bad is None:
                return steps, src, calls
            note = f"LLM plan ({src['tier']}) failed a dry run on a scratch screen ({bad}); rule planner used"
        except Exception as e:  # noqa: BLE001 - model output must never break the run
            note = f"LLM plan unusable ({type(e).__name__}: {e}); rule planner used"
    elif use_llm:
        note = "no LLM gateway configured; rule planner used"
    gid = classify(goal)
    if gid is None:
        raise ValueError("the rule planner knows three goals (download, file, count); pick one or enable the LLM planner")
    steps = [dict(s) for s in GOALS[gid]["steps"]]
    return steps, {"by": "rules", "tier": "offline", "label": "deterministic rule planner", "note": note}, calls


def dry_run(steps: list[dict], variant: str, goal: str) -> str | None:
    """Replays a proposed plan on a scratch screen; returns the failure reason, or None if it works."""
    scratch = Screen("scratch", "scratch", "disposable", variant, world.new_state())
    run = new_run(scratch, goal, copy.deepcopy(steps), {"by": "llm"})
    run_to_end(run)
    if run.status != "done":
        return run.events[-1]["title"]
    return None


def check_expect(state: dict, expect: dict | None, out: str = "") -> bool:
    for k, v in (expect or {}).items():
        if k == "page" and state["page"] != v:
            return False
        if k == "focus" and state["focus"] != v:
            return False
        if k == "field" and state["fields"].get(v) != (expect or {}).get("equals"):
            return False
        if k == "file" and v not in state["files"]:
            return False
        if k == "dir" and v not in state["dirs"]:
            return False
        if k == "out_contains" and not any(v in line for line in state["term"][-3:] + [out]):
            return False
    return True


def when_ok(state: dict, when: dict | None) -> bool:
    return all(state.get(k) == v for k, v in (when or {}).items())


def compatible(want: str, have: str) -> bool:
    return want == have or (want in ACTION_ROLES and have in ACTION_ROLES)


def ground(tree: list[dict], step: dict, heal: bool) -> tuple[dict | None, dict | None]:
    """Returns (node, repair). Exact name first; semantic match and menu expansion only when healing."""
    cands = [n for n in tree if n["interactive"] and compatible(step.get("role", "button"), n["role"])]
    for n in cands:
        if n["name"].lower() == step["target"].lower():
            return n, None
    if not heal:
        return None, None
    scored = sorted(((similarity(step["target"], n["name"]), n) for n in cands), key=lambda t: -t[0])
    if scored and scored[0][0] >= 0.5:
        sc, n = scored[0]
        return n, {"method": "semantic-match", "wanted": step["target"], "found": n["name"], "score": round(sc, 2)}
    return None, None


@dataclass
class Screen:
    id: str
    workspace: str
    mode: str
    variant: str
    state: dict
    controller: str = "agent"


@dataclass
class Run:
    id: str
    screen: Screen
    goal: str
    gid: str | None
    steps: list[dict]
    source: dict
    heal: bool = True
    replay: bool = False
    pixel_only: bool = False
    cursor: int = 0
    status: str = "ready"
    events: list[dict] = field(default_factory=list)
    repairs: list[dict] = field(default_factory=list)
    stats: dict = field(default_factory=lambda: {"perceptions": 0, "actions": 0, "llm_calls": 0, "pixel_hits": 0})
    reperceive: bool = False
    resumed: bool = False

    def _ev(self, kind: str, title: str, ok: bool = True, **extra) -> dict:
        ev = {"i": len(self.events) + 1, "kind": kind, "title": title, "ok": ok, **extra}
        self.events.append(ev)
        return ev

    def _perceive(self) -> list[dict]:
        self.stats["perceptions"] += 1
        return world.nodes(self.screen.state, self.screen.variant)

    def _do(self, action: dict) -> dict:
        self.stats["actions"] += 1
        return world.act(self.screen.state, self.screen.variant, action)

    def _fail(self, title: str, **extra) -> dict:
        self.status = "failed"
        return self._ev("fail", title, ok=False, **extra)

    def _finish(self) -> None:
        self.status = "done"
        if self.gid and not GOALS[self.gid]["check"](self.screen.state):
            self.status = "failed"
            self._ev("fail", "all steps verified but the goal check failed", ok=False)
        else:
            self._ev("done", "goal reached" if self.gid else "all steps verified (free-text goal: no independent goal check)")

    def step(self) -> dict | None:
        if self.status in ("done", "failed"):
            return None
        if self.screen.controller == "human":
            self.status = "paused"
            return self._ev("pause", "human has control; agent paused", ok=True)
        self.status = "running"
        if self.cursor >= len(self.steps):
            self._finish()
            return self.events[-1]
        st = self.steps[self.cursor]
        state = self.screen.state
        if self.reperceive and st["intent"] == "type" and self.cursor > 0:
            prev = self.steps[self.cursor - 1]
            if prev["intent"] == "click" and when_ok(state, prev.get("when")) and not check_expect(state, prev.get("expect")):
                self.cursor -= 1
                self._ev("redo", f"the human changed the screen; redoing step {self.cursor + 1}", step=self.cursor + 1)
                return self.events[-1]
        if not when_ok(state, st.get("when")):
            self.cursor += 1
            return self._ev("skip", f"skip step {self.cursor}: already past {st['when']}", step=self.cursor)
        ev = self._click(st) if st["intent"] == "click" else self._type(st)
        if ev["ok"]:
            self.cursor += 1
            self.reperceive = False
            if self.cursor >= len(self.steps):
                self._finish()
        return ev

    def _type(self, st: dict) -> dict:
        act = {"type": "type", "text": st["text"], "submit": st.get("submit", False)}
        res = self._do(act)
        ok = res["ok"] and check_expect(self.screen.state, st.get("expect"), res.get("out", ""))
        title = f"type {st['text']!r}" + (" + Enter" if st.get("submit") else "")
        if not ok:
            return self._fail(f"{title}: expectation not met", step=self.cursor + 1, detail=res["note"])
        return self._ev("act", title, step=self.cursor + 1, detail=res.get("out") or res["note"], method="keyboard")

    def _click(self, st: dict) -> dict:
        n_step = self.cursor + 1
        title = f"click {st['target']!r}"
        if self.replay and st.get("xy") and not self.reperceive:
            self._do({"type": "click", "x": st["xy"][0], "y": st["xy"][1]})
            if check_expect(self.screen.state, st.get("expect")):
                self.stats["pixel_hits"] += 1
                return self._ev("act", title, step=n_step, method="pixel-replay", detail=f"clicked recorded {st['xy']}, verified")
            if self.pixel_only:
                return self._fail(f"{title}: recorded coordinates are stale", step=n_step, method="pixel-replay")
            self._ev("stale", f"{title}: recorded coordinates no longer work; re-perceiving", ok=True, step=n_step)
        tree = self._perceive()
        node, repair = ground(tree, st, self.heal)
        extra = []
        if node is None and self.heal:
            popup = next((n for n in tree if n.get("haspopup") and not n.get("expanded")), None)
            if popup:
                self._do({"type": "click", "x": popup["x"] + popup["w"] / 2, "y": popup["y"] + popup["h"] / 2})
                extra.append({"method": "expand-menu", "wanted": st["target"], "found": f"opened '{popup['name']}'"})
                tree = self._perceive()
                node, repair = ground(tree, st, self.heal)
        if node is None:
            return self._fail(f"{title}: not found on screen", step=n_step, method="a11y")
        cx, cy = round(node["x"] + node["w"] / 2), round(node["y"] + node["h"] / 2)
        res = self._do({"type": "click", "x": cx, "y": cy})
        if not check_expect(self.screen.state, st.get("expect")):
            return self._fail(f"{title}: expectation not met after click", step=n_step, detail=res["note"])
        for r in extra + ([repair] if repair else []):
            r = {**r, "step": n_step}
            self.repairs.append(r)
            self._ev("heal", f"repair: wanted '{r['wanted']}', {r['method']} -> {r['found']}", step=n_step, repair=r)
        st["xy"] = [cx, cy]
        if repair:
            st["target"] = repair["found"]
        label = f"click {node['name']!r}" if repair else title
        return self._ev("act", label, step=n_step, method="a11y", detail=f"clicked ({cx},{cy}), verified")

    def human_action(self, action: dict) -> dict:
        res = self._do(action)
        self.reperceive = True
        return self._ev("human", f"human: {action.get('type')} -> {res['note']}", ok=res["ok"])

    def view(self) -> dict:
        return {"id": self.id, "screen_id": self.screen.id, "goal": self.goal, "status": self.status,
                "cursor": self.cursor, "total": len(self.steps), "source": self.source, "replay": self.replay,
                "events": self.events, "repairs": self.repairs, "stats": self.stats,
                "steps": [{k: v for k, v in s.items() if k != "xy"} for s in self.steps]}


def new_run(screen: Screen, goal: str, steps: list[dict], source: dict, *, gid: str | None = None,
            heal=True, replay=False, pixel_only=False, llm_calls=0) -> Run:
    run = Run(id=uuid.uuid4().hex[:10], screen=screen, goal=goal, gid=gid, steps=steps, source=source,
              heal=heal, replay=replay, pixel_only=pixel_only)
    run.stats["llm_calls"] = llm_calls
    ev = {"cache": "recipe from the cache (no planning call)", "llm": "plan from the LLM gateway", "rules": "plan from the rule planner"}
    run._ev("plan", f"{ev[source['by']]}: {len(steps)} steps", detail=source.get("note", ""), source=source)
    return run


def run_to_end(run: Run, limit: int = 40) -> Run:
    for _ in range(limit):
        if run.step() is None or run.status in ("done", "failed", "paused"):
            break
    return run
