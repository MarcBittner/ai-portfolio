import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from . import draft, match, screen
from .data import AS_OF

MAX_CASES = 200


class Rejected(Exception):
    pass


class Service:
    def __init__(self) -> None:
        self.cases: dict[int, dict] = {}
        self.log: list[dict] = []
        self.next_id = 1
        self.matcher = "v1"
        self.lock = threading.RLock()

    def _audit(self, who: str, what: str, case_id: int | None = None) -> None:
        self.log.append({"at": time.strftime("%H:%M:%S", time.gmtime()), "who": who, "what": what, "case": case_id})
        del self.log[:-500]

    def _load(self) -> dict:
        return Counter(c["firm"] for c in self.cases.values() if c["status"] == "sent" and c["firm"])

    def create(self, story: str, state: str, simulate_bad: bool = False, visitor: str = "") -> dict:
        as_of = date.fromisoformat(AS_OF)

        def timed(item):
            name, fn = item
            t0 = time.perf_counter()
            out = fn(story, as_of)
            return name, {**out, "ms": round((time.perf_counter() - t0) * 1000, 2)}

        with ThreadPoolExecutor(max_workers=len(screen.STEPS)) as pool:
            steps = dict(pool.map(timed, screen.STEPS.items()))
        v, why = screen.verdict(steps)
        dl = steps["deadline"]
        matches = []
        if v == "match":
            with self.lock:
                matches = match.rank(state, dl["stage"], steps["medical"]["condition"], self.matcher, self._load())
        top = next((m for m in matches if not m["blocked"]), None)
        due = None
        if dl["due"] and dl["days_left"] >= 0:
            due = f"{date.fromisoformat(dl['due']):%B %-d, %Y}"
        message = None if v == "call_now" else draft.write(v, why, due, top and top["name"], simulate_bad, visitor)
        with self.lock:
            cid, self.next_id = self.next_id, self.next_id + 1
            case = {
                "id": cid,
                "story": story,
                "state": state,
                "verdict": v,
                "why": why,
                "steps": steps,
                "matches": matches,
                "firm": top["id"] if top else None,
                "suggested": top["id"] if top else None,
                "message": message,
                "priority": 0 if v == "call_now" else 1 if dl["status"] == "urgent" else 2,
                "status": "waiting",
                "matcher": self.matcher,
            }
            self.cases[cid] = case
            while len(self.cases) > MAX_CASES:
                del self.cases[next(iter(self.cases))]
            self._audit("system", f"screened: {v}", cid)
        return case

    def decide(self, case_id: int, action: str, firm: str | None = None, reason: str = "", who: str = "reviewer") -> dict:
        with self.lock:
            case = self.cases.get(case_id)
            if not case:
                raise Rejected("no such case")
            if case["status"] != "waiting":
                raise Rejected("already decided")
            if action == "send":
                if case["verdict"] == "call_now":
                    raise Rejected("this person needs a phone call: nothing can be sent from here")
                pick = firm or case["firm"]
                if pick != case["suggested"]:
                    row = next((m for m in case["matches"] if m["id"] == pick), None)
                    if not row:
                        raise Rejected("that firm is not an option for this case")
                    if row["blocked"]:
                        raise Rejected(f"{row['name']}: {', '.join(row['blocked'])}")
                    if len(reason.strip()) < 8:
                        raise Rejected("say why you are overriding the suggestion")
                    case["message"] = draft.write(case["verdict"], case["why"], self._due(case), row["name"])
                    self._audit(who, f"changed firm to {row['name']}: {reason.strip()}", case_id)
                case["firm"] = pick
                case["status"] = "sent"
                case["overridden"] = pick != case["suggested"]
                self._audit(who, "approved and sent (simulated)", case_id)
            else:
                case["status"] = "called"
                self._audit(who, "marked as handled by phone", case_id)
            return case

    @staticmethod
    def _due(case: dict) -> str | None:
        d = case["steps"]["deadline"]
        return f"{date.fromisoformat(d['due']):%B %-d, %Y}" if d["due"] and d["days_left"] >= 0 else None

    def ship(self, version: str) -> dict:
        g = match.gate(version)
        with self.lock:
            if not g["ship"]:
                self._audit("release gate", f"blocked matcher {version}")
                raise Rejected("blocked: " + "; ".join(c["name"] for c in g["checks"] if not c["ok"]))
            self.matcher = version
            self._audit("release gate", f"matcher {version} is now live")
        return {"matcher": version}

    def dashboard(self) -> dict:
        with self.lock:
            cases = list(self.cases.values())
            sent = [c for c in cases if c["status"] == "sent" and c["verdict"] == "match"]
            queue = sorted((c for c in cases if c["status"] == "waiting"), key=lambda c: (c["priority"], c["id"]))
            drafts = [c["message"] for c in cases if c["message"]]
            return {
                "matcher": self.matcher,
                "total": len(cases),
                "by_verdict": dict(Counter(c["verdict"] for c in cases)),
                "waiting": len(queue),
                "urgent_waiting": sum(c["priority"] < 2 for c in queue),
                "override_rate": round(sum(bool(c.get("overridden")) for c in sent) / len(sent), 2) if sent else None,
                "drafts_rejected": sum(bool(d["rejected"]) for d in drafts),
                "drafts": len(drafts),
                "queue": [{"id": c["id"], "verdict": c["verdict"], "priority": c["priority"], "why": c["why"], "state": c["state"], "deadline": c["steps"]["deadline"]["finding"]} for c in queue[:30]],
            }
