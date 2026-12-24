"""Everything the page, the MCP endpoint and the evaluation do. They all call this one class."""
import threading
import time
import uuid
from collections import OrderedDict
from pathlib import Path

from langgraph.types import Command

from . import flows, judge, llm, serve
from .answers import write
from .library import SAMPLE_BUILDS, sample_answers, sample_map
from .models import VERDICTS, AppMap
from .search import LIMIT
from .store import Refusal, Store

FIRST_BUILDS = SAMPLE_BUILDS[:2]
OPEN_CONVERSATIONS = 200


class Unknown(LookupError):
    pass


class Service:
    def __init__(self, folder: Path, chat: llm.Chat | None = None, limit: int = LIMIT):
        folder.mkdir(parents=True, exist_ok=True)
        self.name = folder.name
        self.store = Store(folder / "library.db")
        self.saver = flows.checkpoints(folder / "checkpoints.db")
        self.limit = limit
        self.repairs = flows.repair_graph(self.store, self.saver, chat, limit)
        self.asking = flows.ask_graph(self.store, self.saver, chat)
        self.open: OrderedDict[str, None] = OrderedDict()
        self.locks: dict[str, threading.Lock] = {}
        self.guard = threading.Lock()
        with self.store.read() as c:
            empty = not self.store.builds(c)
        if empty:
            self.reset()

    def close(self) -> None:
        self.saver.conn.close()

    def lock(self, key: str) -> threading.Lock:
        with self.guard:
            return self.locks.setdefault(key, threading.Lock())

    def reset(self) -> None:
        with self.store.read() as c:
            old = [r["id"] for r in c.execute("SELECT id FROM repairs")]
        with self.store.write() as c:
            self.store.clear(c)
            for b in FIRST_BUILDS:
                self.store.add_build(c, sample_map(b))
            for a in sample_answers():
                self.store.add_version(c, a, flows.REVIEWER, a.verified_on, "written by a person")
            for b in FIRST_BUILDS:
                self._replay(c, b)
        with self.guard:
            conversations, self.open = list(self.open), OrderedDict()
            self.locks.clear()
        for thread in old + conversations:
            self.saver.delete_thread(thread)

    def _replay(self, c, build: str) -> dict:
        m = self.store.map(c, build)
        versions = self.store.versions(c)
        started = time.perf_counter()
        judged = [(v, judge.judge(v["parsed"], m, self.limit, pictures=True)) for v in versions]
        elapsed = (time.perf_counter() - started) * 1000
        for v, j in judged:
            self.store.add_evidence(c, v, m, j)
        at = c.execute("SELECT position FROM builds WHERE build = ?", (build,)).fetchone()[0]
        # Shown for a build: the version that was approved for it or for an earlier one, not a later repair.
        shown = {v["answer"]: (v, j) for v, j in judged if v["position"] is None or v["position"] <= at}
        rows = [{"id": v["answer"], "title": j.title, "version": v["version"], "verdict": j.verdict,
                 "depends_on": j.depends_on, "explanation": j.explanation, "states_visited": j.states_visited,
                 "words_only_missing": judge.words_only(v["parsed"], m)} for v, j in shown.values()]
        rows.sort(key=lambda r: (VERDICTS.index(r["verdict"]), r["id"]))
        return {"build": build, "map_hash": m.digest(), "elapsed_ms": round(elapsed, 1), "summary": summary(rows),
                "answers": rows}

    def replay(self, build: str) -> dict:
        with self.store.write() as c:
            self._known(c, build)
            return self._replay(c, build)

    def _known(self, c, build: str) -> AppMap:
        try:
            return self.store.map(c, build)
        except KeyError:
            raise Unknown(f"Build {build} is not published") from None

    def overview(self) -> dict:
        with self.store.read() as c:
            builds = [dict(b) for b in self.store.builds(c)]
            answers = c.execute("SELECT count(DISTINCT answer) FROM versions").fetchone()[0]
            gaps = self.store.gaps(c)
            approved = c.execute("SELECT count(*) FROM versions WHERE repair IS NOT NULL").fetchone()[0]
            facts = {k: f.model_dump() for k, f in self.store.map(c, builds[-1]["build"]).facts.items()}
        have = [b["build"] for b in builds]
        return {"library": self.name, "builds": builds, "current": have[-1], "next": next((b for b in SAMPLE_BUILDS if b not in have), None),
                "answers": answers, "gaps": gaps, "facts": facts, "waiting": self.waiting(),
                "approved_repairs": approved, "model": llm.configured() is not None}

    def answer(self, answer: str, build: str) -> dict:
        with self.store.read() as c:
            m = self._known(c, build)
            versions = self.store.versions(c, answer)
            at = next(b["position"] for b in self.store.builds(c) if b["build"] == build)
        shown = [v for v in versions if v["position"] is None or v["position"] <= at]
        if not shown:
            raise Unknown(f"No answer {answer} for build {build}")
        v = shown[-1]
        j = judge.judge(v["parsed"], m, self.limit, pictures=True)
        return {**j.model_dump(), "version": v["version"], "build": build, "verified_on": v["approved_for"],
                "goal": str(v["parsed"].goal), "steps": [s.model_dump() for s in v["parsed"].steps],
                "words_only_missing": judge.words_only(v["parsed"], m), "markdown": v["text"],
                "repair": next((r for r in self.waiting() if r["answer_id"] == answer), None)}

    def publish(self, build: str) -> dict:
        if build not in SAMPLE_BUILDS:
            raise Unknown(f"There is no build {build}")
        with self.store.write() as c:
            have = [b["build"] for b in self.store.builds(c)]
            if build not in have and build != SAMPLE_BUILDS[len(have)]:
                raise Refusal(f"Publish {SAMPLE_BUILDS[len(have)]} first")
            self.store.add_build(c, sample_map(build))
            return self._replay(c, build)

    def waiting(self) -> list[dict]:
        with self.store.read() as c:
            ids = [r["id"] for r in c.execute("SELECT id FROM repairs WHERE status = 'waiting' ORDER BY created_at, id")]
        return [r for i in ids if (r := self.repair(i))]

    def repair(self, rid: str) -> dict | None:
        s = flows.state(self.repairs, rid)
        if not s.get("status"):
            return None
        r = judge.Repair.model_validate(s["repair"])
        with self.store.read() as c:
            latest = self.store.builds(c)[-1]
            m = self.store.map(c, s["build"])
            row = c.execute("SELECT status FROM repairs WHERE id = ?", (rid,)).fetchone()
        # A refused approval leaves "stale" in the flow, but the repair itself still waits for a person.
        waits = row is not None and row["status"] == "waiting" and s["status"] in ("waiting", "stale")
        if r.answer:
            r.runs = judge.judge(r.answer, m, self.limit, pictures=True).runs
        return {"id": rid, "answer_id": s["answer"], "status": "waiting" if waits else s["status"],
                "message": r.message if waits else s["message"],
                "build": s["build"], "map_hash": s["map_hash"], "text_hash": s["text_hash"],
                "stale": latest["map_hash"] != s["map_hash"], "current_build": latest["build"],
                "wording": s["wording"], "version": s.get("version"), "controls": r.controls,
                "states_visited": r.states_visited, "refused": r.refused and r.refused.model_dump(),
                "dropped_notes": r.dropped_notes, "runs": [x.model_dump() for x in r.runs],
                "steps": list(dict.fromkeys(x.text for x in r.answer.steps)) if r.answer else [],
                "markdown": write(r.answer) if r.answer else ""}

    def draft(self, answer: str) -> dict:
        with self.lock("draft " + answer):
            try:
                m, latest = flows.current(self.store, answer)
            except KeyError:
                raise Unknown(f"No answer {answer}") from None
            if waiting := next((r for r in self.waiting() if r["answer_id"] == answer), None):
                return waiting
            if judge.judge(latest["parsed"], m, self.limit).verdict == "works":
                raise Refusal(f"{answer} already reaches its goal on {m.build}")
            rid = uuid.uuid4().hex
            with self.store.write() as c:
                c.execute("INSERT INTO repairs VALUES (?,?,'waiting',datetime('now'))", (rid, answer))
            try:
                flows.advance(self.repairs, rid, {"id": rid, "answer": answer})
            except BaseException:
                with self.store.write() as c:
                    c.execute("DELETE FROM repairs WHERE id = ?", (rid,))
                raise
            return self.repair(rid)

    def decide(self, rid: str, decision: str) -> dict:
        with self.lock(rid):
            with self.store.read() as c:
                row = c.execute("SELECT status FROM repairs WHERE id = ?", (rid,)).fetchone()
            if row is None:
                raise Unknown("There is no such repair. The sample data may have been reset.")
            if row["status"] != "waiting":
                raise Refusal("This repair was already decided.")
            after = flows.advance(self.repairs, rid, Command(resume=decision))
            if decision == "approve" and after["status"] != "approved":
                raise Refusal(after["message"])
            # Another process may write to the same flow after this one, so the result comes from this run.
            return {**self.repair(rid), **{k: after.get(k) for k in ("status", "message", "version")}}

    def ask(self, question: str, build: str, facts: dict[str, str] | None = None,
            conversation: str | None = None) -> serve.Reply:
        facts = self._facts(facts or {})
        if conversation and conversation in self.open:
            with self.lock(conversation):
                s = flows.state(self.asking, conversation)
                if s.get("build") == build and s["reply"]["status"] == "question":
                    fact = s["reply"]["question"]["fact"]
                    # Asking again without the fact counts as not knowing it, or the question would never end.
                    flows.advance(self.asking, conversation, Command(resume={fact: serve.UNKNOWN, **facts}))
                    return self._reply(conversation)
        thread = uuid.uuid4().hex
        flows.advance(self.asking, thread, {
            "question": question, "build": build, "facts": {k: v for k, v in facts.items() if k != serve.TOPIC},
            "asked": [], "topic": facts.get(serve.TOPIC)})
        with self.guard:
            self.open[thread] = None
            late = [self.open.popitem(last=False)[0] for _ in range(len(self.open) - OPEN_CONVERSATIONS)]
        for t in late:
            self.saver.delete_thread(t)
        return self._reply(thread)

    def _reply(self, thread: str) -> serve.Reply:
        reply = serve.Reply.model_validate(flows.state(self.asking, thread)["reply"])
        if reply.status == "question":
            reply.conversation_id = thread
        else:
            with self.guard:
                self.open.pop(thread, None)
                self.locks.pop(thread, None)
            self.saver.delete_thread(thread)
        return reply

    def _facts(self, given: dict[str, str]) -> dict[str, str]:
        with self.store.read() as c:
            known = self.store.map(c, self.store.builds(c)[-1]["build"]).facts
        out = {}
        for k, v in given.items():
            if k == serve.TOPIC:
                out[k] = v
                continue
            if k not in known:
                raise ValueError(f"unknown fact '{k}'. Known facts: {', '.join(known)}")
            match = next((x for x in [*known[k].values, serve.UNKNOWN] if x.casefold() == v.strip().casefold()), None)
            if match is None:
                raise ValueError(f"{k} is one of {', '.join(known[k].values)} or unknown, not '{v}'")
            out[k] = match
        return out


def summary(rows: list[dict]) -> dict:
    wrong = [r for r in rows if r["verdict"] == "wrong-result"]
    broken = [r for r in rows if r["verdict"] not in ("works", "not-checked")]
    return {"answers": len(rows), "wrong": len(wrong),
            "wrong_passed_by_words": sum(not r["words_only_missing"] for r in wrong), "need_attention": len(broken),
            "need_attention_passed_by_words": sum(not r["words_only_missing"] for r in broken)}
