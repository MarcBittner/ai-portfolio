"""Per-visitor shift state: tickets, simulated clock, reply gate, feedback board."""

from __future__ import annotations

import re
import threading
import time
from collections import OrderedDict

from . import rules
from .cluster import render
from .scenarios import BY_ID, SLA_MIN, START_NOW_MIN, TICKETS, apply_patch, fresh_spec

PRIOR_FEEDBACK = {"probe-port-drift": 2, "envgroup-rename": 4, "oom-visibility": 7, "push-before-deploy": 3,
                  "ng-ceiling": 5, "helm-lock": 2, "irsa-trust-hint": 3}
MINUTES = {"triage": 4, "wrong": 6, "fix": 5, "reply": 3}


def hhmm(minute: int) -> str:
    t = 9 * 60 + minute
    return f"{t // 60:02d}:{t % 60:02d}"


def lint_reply(text: str) -> list[dict]:
    words = len(text.split())
    low = text.lower()
    checks = [
        ("cause", "Names the root cause in plain words", bool(re.search(r"\b(because|caused|the cause)\b", low)), "Say why it happened, not just what you did."),
        ("change", "Says what we changed", bool(re.search(r"\bwe (re-?attached|raised|rolled|pointed|corrected|updated|set|changed|refreshed|fixed|added)\b", low)), "State the change we made, starting with 'We'."),
        ("verify", "Tells them how to confirm", bool(re.search(r"kubectl|helm|you can confirm|check that", low)), "Give one command or place they can check."),
        ("prevent", "Gives one way to prevent a repeat", bool(re.search(r"going forward|to prevent|next time", low)), "Add a 'Going forward' line."),
        ("length", f"Fits one screen (50-200 words; now {words})", 50 <= words <= 200, "Keep it between 50 and 200 words."),
        ("tone", "No condescending words (just, simply, obviously)", not re.search(r"\b(just|simply|obviously|clearly|as i said|you should have)\b", low), "Drop words that imply the fix was trivial or their fault."),
    ]
    return [{"id": i, "label": label, "ok": ok, "hint": "" if ok else hint} for i, label, ok, hint in checks]


class Ticket:
    def __init__(self, meta: dict):
        self.meta = meta
        self.spec = fresh_spec(meta["id"])
        self.status = "open"
        self.triaged = False
        self.log: list[dict] = [{"at": meta["created"], "text": f"Ticket opened by {meta['customer']} ({meta['contact']})"}]
        self.actions_done: list[dict] = []
        self.mitigated_at: int | None = None
        self.resolved_at: int | None = None
        self.reply: str | None = None
        self.reply_sent = False
        self.feedback_sent = False
        self.base = triage_base(meta["id"])

    def snap(self):
        return render(self.spec)


def triage_base(tid: str) -> dict:
    s = render(fresh_spec(tid))
    t = rules.triage(s)
    top = next(f for f in t["findings"] if f["matched"])
    return {"result": t, "top": top, "snap": s}


class Session:
    def __init__(self):
        self.now = START_NOW_MIN
        self.tickets = {t["id"]: Ticket(t) for t in TICKETS}
        self.feedback: dict[str, dict] = {}
        self.touched = time.time()

    def note(self, t: Ticket, text: str):
        t.log.append({"at": self.now, "text": text})

    def summary(self, t: Ticket) -> dict:
        m = t.meta
        due = m["created"] + SLA_MIN[m["sev"]]
        return {"id": m["id"], "sev": m["sev"], "customer": m["customer"], "cloud": m["cloud"], "title": m["title"],
                "status": t.status, "created": hhmm(m["created"]), "age_min": self.now - m["created"],
                "due": hhmm(due), "due_in_min": due - self.now, "mitigated_in_min": (t.mitigated_at - m["created"]) if t.mitigated_at is not None else None,
                "sla_min": SLA_MIN[m["sev"]], "within_sla": (t.mitigated_at <= due) if t.mitigated_at is not None else None}

    def state(self) -> dict:
        order = sorted(self.tickets.values(), key=lambda t: (t.status == "resolved", t.meta["sev"], t.meta["created"]))
        return {"now": hhmm(self.now), "now_min": self.now, "tickets": [self.summary(t) for t in order],
                "counts": {s: sum(1 for t in self.tickets.values() if t.status == s) for s in ("open", "mitigated", "resolved")},
                "feedback": self.feedback_board()}

    def view(self, tid: str) -> dict:
        t = self.tickets[tid]
        m = t.meta
        snap = t.snap()
        out = {**self.summary(t), "contact": m["contact"], "cluster": m["cluster"], "message": m["message"],
               "health": snap.health, "sections": snap.sections, "log": [{"time": hhmm(x["at"]), "text": x["text"]} for x in t.log],
               "actions": [{k: a[k] for k in ("id", "kind", "label", "cmd")} for a in m["actions"]],
               "actions_done": t.actions_done, "triaged": t.triaged, "reply": t.reply, "reply_sent": t.reply_sent,
               "feedback_sent": t.feedback_sent, "feedback": m["feedback"]}
        if t.triaged:
            out["triage"] = self.triage_view(t)
        if t.reply is not None:
            out["lint"] = lint_reply(t.reply)
        return out

    def triage_view(self, t: Ticket) -> dict:
        b = t.base
        findings = b["result"]["findings"]
        top = b["top"]
        rule = rules.BY_RULE[top["id"]]
        fix_action = next(a["id"] for a in t.meta["actions"] if a["kind"] == "fix")
        return {"findings": findings, "top": top["id"], "headline": top["title"], "confidence": top["confidence"],
                "fix_text": rules.text_for(top["id"], "fix", b["snap"], top["facts"]),
                "family": rule.family, "recommended_action": fix_action}

    def run_triage(self, tid: str) -> dict:
        t = self.tickets[tid]
        if not t.triaged:
            t.triaged = True
            self.now += MINUTES["triage"]
            top = t.base["top"]
            self.note(t, f"Triage: {top['title']} ({top['confidence']} confidence, {sum(1 for f in t.base['result']['findings'] if not f['matched'])} causes ruled out)")
        return self.view(tid)

    def do_action(self, tid: str, aid: str) -> dict:
        t = self.tickets[tid]
        act = next((a for a in t.meta["actions"] if a["id"] == aid), None)
        if act is None:
            raise KeyError(aid)
        if t.status != "open" and act["kind"] != "blocked":
            return {"error": "This ticket is already mitigated.", **self.view(tid)}
        entry = {"id": aid, "kind": act["kind"], "label": act["label"], "cmd": act["cmd"], "at": hhmm(self.now), "result": act["result"]}
        if act["kind"] == "blocked":
            entry["outcome"] = "blocked"
            self.note(t, f"Guardrail refused: {act['label']}")
        else:
            apply_patch(t.spec, act.get("patch", {}))
            self.now += MINUTES[act["kind"]]
            snap = t.snap()
            entry["outcome"] = "fixed" if snap.health["ok"] else "no-change"
            entry["health"] = snap.health["summary"]
            self.note(t, f"Applied: {act['label']} -> {'healthy' if snap.health['ok'] else 'still failing'}")
            if snap.health["ok"]:
                t.status = "mitigated"
                t.mitigated_at = self.now
                self.note(t, f"Mitigated in {self.now - t.meta['created']} min (target {SLA_MIN[t.meta['sev']]})")
        t.actions_done.append(entry)
        out = self.view(tid)
        out["last_action"] = entry
        return out

    def draft_reply(self, tid: str) -> dict:
        t = self.tickets[tid]
        if t.status == "open" or not t.triaged:
            return {"error": "Run triage and mitigate first: the reply states what was changed."}
        if t.reply is None:
            top = t.base["top"]
            facts, snap = top["facts"], t.base["snap"]
            body = rules.text_for(top["id"], "reply", snap, facts)
            verify = rules.text_for(top["id"], "verify", snap, facts)
            prevent = rules.text_for(top["id"], "prevent", snap, facts)
            t.reply = (f"Hi {t.meta['contact']},\n\n{body}\n\nTo confirm on your side you can run `{verify}`; "
                       f"it should now show: {t.snap().health['summary']}.\n\n{prevent}\n\n"
                       "If anything looks different, reply here and I will pick it up straight away.\n\n- DevOps Support (on-call, ET)")
        return self.view(tid)

    def submit_reply(self, tid: str, text: str, approve: bool) -> dict:
        t = self.tickets[tid]
        if t.status == "open":
            return {"error": "Mitigate the incident before replying."}
        t.reply = text[:4000]
        lint = lint_reply(t.reply)
        if approve:
            bad = [c for c in lint if not c["ok"]]
            if bad:
                return {"error": "Checklist not clear: " + "; ".join(c["hint"] for c in bad), **self.view(tid)}
            if not t.reply_sent:
                t.reply_sent = True
                t.status = "resolved"
                self.now += MINUTES["reply"]
                t.resolved_at = self.now
                self.note(t, "Reply approved and marked sent (the demo sends nothing); ticket resolved")
        return self.view(tid)

    def relay_feedback(self, tid: str) -> dict:
        t = self.tickets[tid]
        if not t.triaged:
            return {"error": "Run triage first: feedback should cite the diagnosed cause."}
        if not t.feedback_sent:
            t.feedback_sent = True
            fb = t.meta["feedback"]
            self.feedback[fb["key"]] = {**fb, "ticket": tid, "customer": t.meta["customer"]}
            self.note(t, f"Relayed to engineering: {fb['title']}")
        return self.view(tid)

    def feedback_board(self) -> list[dict]:
        rows = [{"key": k, "title": v["title"], "category": v["category"], "detail": v["detail"], "ticket": v["ticket"], "customer": v["customer"],
                 "count": PRIOR_FEEDBACK.get(k, 0) + 1, "prior": PRIOR_FEEDBACK.get(k, 0)} for k, v in self.feedback.items()]
        return sorted(rows, key=lambda r: -r["count"])

    def handoff(self) -> dict:
        lines = [f"# Shift handoff, {hhmm(self.now)} ET", ""]
        groups = {"open": "Open, needs the next on-call", "mitigated": "Mitigated, reply or follow-up pending", "resolved": "Resolved this shift"}
        for st, head in groups.items():
            ts = [t for t in self.tickets.values() if t.status == st]
            lines += [f"## {head} ({len(ts)})"]
            if not ts:
                lines.append("- none")
            for t in sorted(ts, key=lambda t: t.meta["sev"]):
                m = t.meta
                s = f"- {m['id']} sev{m['sev']} {m['customer']} ({self.tickets[m['id']].meta['cloud']}): {m['title']}"
                if st == "open":
                    due = m["created"] + SLA_MIN[m["sev"]]
                    s += f". First-mitigation target {hhmm(due)} ET ({due - self.now} min)"
                    if t.triaged:
                        s += f". Diagnosed: {t.base['top']['title']}; not yet fixed"
                else:
                    s += f". Cause: {t.base['top']['title']}. Mitigated in {t.mitigated_at - m['created']} min"
                    tried = [a for a in t.actions_done if a["outcome"] == "no-change"]
                    if tried:
                        s += f" after {len(tried)} ineffective attempt(s)"
                    if st == "mitigated":
                        s += ". Customer reply not sent"
                lines.append(s)
        lines += ["", "## Relayed to engineering"]
        board = self.feedback_board()
        lines += [f"- {r['title']} ({r['category']}; {r['count']} tickets in 30 days)" for r in board] or ["- none yet"]
        return {"markdown": "\n".join(lines)}

    def console(self, tid: str, cmd: str) -> dict:
        t = self.tickets[tid]
        snap = t.snap()
        raw = " ".join(cmd.split())
        norm = re.sub(r"\s+(-n|--namespace)[ =]\S+", "", raw)
        norm = re.sub(r"\s+-o\s+wide", "", norm).lower()
        head = norm.split(" ")[:2]
        if head[0] not in ("kubectl", "helm", "aws") or not norm:
            return {"ok": False, "output": ["error: this console runs read-only kubectl, helm and aws commands against the simulated cluster."]}
        if len(head) > 1 and head[1] in ("apply", "delete", "patch", "set", "scale", "rollout", "rollback", "upgrade", "uninstall", "create", "annotate", "replace", "edit",
                                         "update-nodegroup-config", "update-assume-role-policy", "put-image", "attach-role-policy") and "status" not in norm:
            return {"ok": False, "output": ["error: read-only console. Changes go through the Fix tab, where they are guarded and logged."]}
        for sec in snap.sections:
            if norm in sec["keys"] or norm == sec["cmd"].lower():
                return {"ok": True, "section": sec["id"], "output": sec["lines"]}
        sugg = [sec["cmd"] for sec in snap.sections]
        return {"ok": False, "output": [f"error: no output recorded for `{raw}` on this cluster.", "Try one of:"] + sugg}


class Store:
    def __init__(self, cap=300, ttl=6 * 3600):
        self.cap, self.ttl = cap, ttl
        self.sessions: OrderedDict[str, Session] = OrderedDict()
        self.lock = threading.Lock()

    def get(self, sid: str) -> Session:
        with self.lock:
            now = time.time()
            for k in [k for k, s in self.sessions.items() if now - s.touched > self.ttl]:
                del self.sessions[k]
            s = self.sessions.get(sid)
            if s is None:
                s = self.sessions[sid] = Session()
                while len(self.sessions) > self.cap:
                    self.sessions.popitem(last=False)
            s.touched = now
            self.sessions.move_to_end(sid)
            return s

    def reset(self, sid: str) -> Session:
        with self.lock:
            s = self.sessions[sid] = Session()
            return s


assert set(BY_ID) == {t["id"] for t in TICKETS}
