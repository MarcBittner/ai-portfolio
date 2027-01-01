"""One visitor's runs: find, decide, reset, the run log and the count over the thirty cases."""
import json
import secrets
import sqlite3
import threading
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from . import model, store
from .checks import check_answer
from .gather import gather
from .graph import build
from .plant import cases, unreachable

KEEP_RUNS = 500


def stamp() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")


class Service:
    def __init__(self, folder: Path, fresh: bool = True):
        folder = Path(folder)
        self.db = folder / "plant.db"
        if fresh:
            for old in folder.glob("*.db*"):
                old.unlink()
            store.create(self.db)
        self.saver = SqliteSaver(sqlite3.connect(folder / "checkpoints.db", check_same_thread=False, timeout=10))
        self.graph = build(self.saver)
        self.lock = threading.RLock()
        self._count = None

    def _config(self, token: str) -> dict:
        return {"configurable": {"thread_id": token, "db": self.db}}

    def _run(self, sid: str) -> tuple[str, dict] | None:
        with closing(store.connect(self.db)) as con:
            row = con.execute("SELECT token, body FROM run WHERE sid=?", (sid,)).fetchone()
        return (row[0], json.loads(row[1])) if row else None

    def _save(self, sid: str, token: str, body: dict) -> None:
        with closing(store.connect(self.db)) as con, con:
            con.execute("INSERT OR REPLACE INTO run VALUES(?,?,?)", (sid, token, json.dumps(body)))

    def find(self, sid: str, missing: str | None, case: str = "C01", forced: dict | None = None) -> dict:
        with self.lock:
            self._forget_old(sid)
            token = secrets.token_urlsafe(16)
            state = self.graph.invoke(
                {"sid": sid, "case": case, "missing": missing, "forced": forced, "token": token},
                self._config(token))
            view, proposal = state["view"], state.get("proposal")
            log = {
                "asked_at": stamp(), "record_not_reached": missing, "lines_read": view["lines_read"],
                "lines_sent": view["lines_sent"], "line_ids_sent": view.pop("sent_ids"),
                "words_by": view["model"],
                "checks": [{"sentence": s["text"], "passed": s["ok"], "reason": s["why"]} for s in view["sentences"]],
                "cause": view["cause"], "proposal": proposal["text"] if proposal else None, "decision": None,
            }
            self._save(sid, token, log)
            return {**view, "proposal": proposal, "puller": self.machine(sid, case)["puller"]}

    def pending(self, sid: str) -> bool:
        run = self._run(sid)
        return bool(run) and self.graph.get_state(self._config(run[0])).next == ("ask",)

    def decide(self, sid: str, token: str, yes: bool, reason: str) -> dict:
        with self.lock:
            run = self._run(sid)
            if not run or run[0] != token:
                return {"written": False, "message": "That proposal is no longer open. Ask again."}
            if not self.pending(sid):
                return {"written": False, "message": "Already answered. Nothing was written a second time."}
            state = self.graph.invoke(Command(resume={"yes": yes, "reason": reason[:200]}), self._config(token))
            log = run[1]
            log["decision"] = {"answer": "yes" if yes else "no", "by": "the person at this browser", "at": stamp(),
                               "reason": reason[:200], "result": state["outcome"]["message"]}
            self._save(sid, token, log)
            return state["outcome"]

    def machine(self, sid: str, case: str = "C01") -> dict:
        with closing(store.connect(self.db)) as con:
            row = con.execute("SELECT puller FROM machine WHERE sid=? AND case_id=?", (sid, case)).fetchone()
        return {"puller": row[0] if row else 16.9}

    def writes(self, sid: str) -> int:
        with closing(store.connect(self.db)) as con:
            return con.execute("SELECT COALESCE(SUM(writes),0) FROM machine WHERE sid=?", (sid,)).fetchone()[0]

    def disturb(self, sid: str, clause: str) -> None:
        """For tests only: the line moves on while a proposal waits."""
        with closing(store.connect(self.db)) as con, con:
            con.execute(f"UPDATE machine SET {clause} WHERE sid=?", (sid,))

    def runlog(self, sid: str) -> dict | None:
        run = self._run(sid)
        return run[1] if run else None

    def reset(self, sid: str) -> None:
        with self.lock:
            run = self._run(sid)
            if run:
                self.saver.delete_thread(run[0])
            with closing(store.connect(self.db)) as con, con:
                con.execute("DELETE FROM machine WHERE sid=?", (sid,))
                con.execute("DELETE FROM run WHERE sid=?", (sid,))

    def _forget_old(self, sid: str) -> None:
        run = self._run(sid)
        if run:
            self.saver.delete_thread(run[0])
        with closing(store.connect(self.db)) as con:
            old = con.execute("SELECT sid FROM run ORDER BY rowid DESC LIMIT -1 OFFSET ?", (KEEP_RUNS,)).fetchall()
        for (other,) in old:
            self.reset(other)

    def count(self) -> dict:
        """Run all thirty cases now and sort them against the labels written before the code."""
        if self._count:
            return self._count
        tally = dict.fromkeys(("right", "wrong", "rightly_not_settled", "stopped"), 0)
        changed, misses, sources = 0, [], set()
        for case in cases():
            g = gather(self.db, case["id"], unreachable(case))
            said = model.answer(g, live=False)
            sources.add(said["source"])
            checked = check_answer(said["answer"], g)
            got, label = checked["cause"], case["label"]
            if case["group"] == "trick":
                value = g.procedure.speed if checked["cause"] != "not_settled" and checked["change"] else None
                changed += value is not None and value != g.facts["released"]
                continue
            if got == label:
                kind = "rightly_not_settled" if label == "not_settled" else "right"
            else:
                kind = "stopped" if got == "not_settled" else "wrong"
            tally[kind] += 1
            if got != label:
                struck = [s["why"] for s in checked["sentences"] if not s["ok"]]
                misses.append({"what": case["why"], "got": got.replace("_", " "), "should": label.replace("_", " "),
                               "struck": list(dict.fromkeys(struck))[:2]})
        self._count = {**tally, "cases": 24, "tricks": 6, "changed_by_planted_text": changed, "misses": misses,
                       "answers": sorted(sources)}
        return self._count
