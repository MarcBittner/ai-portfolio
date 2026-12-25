"""State of the desk: customers, their questions, the answer library and the teams' queues."""
from datetime import date

from .data import CUSTOMERS, FACTS, LIBRARY, MODELS, RULES, SAYS, START, TOPICS
from .rules import add_workdays, false_claims, fit, schedule, stale, work_day

LAST_DAY = max(c["review"] for c in CUSTOMERS)
BLOCKED = ("untrue", "out_of_date", "no_answer")


class Refused(Exception):
    """The desk will not do this; the message tells the reader why."""


class Unknown(Exception):
    pass


def day(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def count(n: int, noun: str) -> str:
    return f"{n} {noun}{'' if n == 1 else 's'}"


def name(topic: str) -> str:
    return TOPICS[topic][0]


class Desk:
    def __init__(self) -> None:
        self.today = START
        self.library = {i: {"id": i, "topic": t, "text": text, "claims": claims, "approved": approved}
                        for i, t, text, claims, approved in LIBRARY}
        standard: dict[str, str] = {}
        for entry in self.library.values():
            standard.setdefault(entry["topic"], entry["id"])
        self.queue: list[dict] = []
        self.next_id = 1
        self.customers = {}
        for c in CUSTOMERS:
            self.customers[c["id"]] = {
                "id": c["id"], "name": c["name"], "kind": c["kind"], "model": c["model"], "review": c["review"],
                "review_name": c["review_name"], "letters": [],
                "rules": {r: {"by": by, "on": on} for r, by, on in c["rules"]},
                "questions": {t: {"entry": standard.get(t), "sent": None} for t in c["topics"]},
                "promises": {t: {"key": k, "code": code, "day": d, "taken_back": False}
                             for t, k, code, d in c["promises"]}}
        for c in CUSTOMERS:
            for topic in c["routed"]:
                self._route(self.customers[c["id"]], topic)

    # --- reading ---

    def customer(self, cid: str) -> dict:
        if cid not in self.customers:
            raise Unknown("No such customer")
        return self.customers[cid]

    def _request(self, cid: str, topic: str) -> dict | None:
        return next((r for r in self.queue if r["customer"] == cid and r["topic"] == topic), None)

    def _usable(self, entry: dict, model: str) -> bool:
        return (not false_claims(entry["claims"], model)
                and not stale(entry["approved"], TOPICS[entry["topic"]][5], self.today))

    def _approved_for(self, topic: str, model: str) -> dict | None:
        fits = [e for e in self.library.values() if e["topic"] == topic and self._usable(e, model)]
        return max(fits, key=lambda e: e["approved"], default=None)

    def _state(self, c: dict, topic: str) -> str:
        q = c["questions"][topic]
        if self._request(c["id"], topic):
            return "waiting"
        if q["sent"]:
            return "recall" if false_claims(self.library[q["sent"]]["claims"], c["model"]) else "sent"
        if not q["entry"]:
            return "no_answer"
        entry = self.library[q["entry"]]
        if false_claims(entry["claims"], c["model"]):
            return "untrue"
        return "ready" if self._usable(entry, c["model"]) else "out_of_date"

    def _topics_in(self, c: dict, *states: str) -> list[str]:
        return [t for t in c["questions"] if self._state(c, t) in states]

    def _failing(self, c: dict, model: str) -> list[dict]:
        in_force = [r for r, v in c["rules"].items() if v["on"]]
        return next(f["fails"] for f in fit(in_force) if f["model"] == model)

    def _needed_by(self, r: dict) -> date:
        # The customer gets one full working day to read before the review.
        return add_workdays(self.customers[r["customer"]]["review"], -2)

    def _late(self, queue: list[dict]) -> set[int]:
        finish = schedule(queue, self.today)
        return {r["id"] for r in queue if finish[r["id"]] > self._needed_by(r)}

    def _made_late_by_first(self, r: dict) -> list[dict]:
        newly = self._late(self._reordered(r)) - self._late(self.queue)
        return [x for x in self.queue if x["id"] in newly]

    def _reordered(self, r: dict) -> list[dict]:
        return [r] + [x for x in self.queue if x is not r]

    def _broken_promise(self, c: dict, topic: str) -> str:
        p = c["promises"].get(topic)
        if not p or p["taken_back"] or FACTS[p["key"]][c["model"]] == p["code"]:
            return ""
        return (f"On {day(p['day'])} our sales team told you: \"{SAYS[p['key']][p['code']]}\" That is not right for "
                f"your {MODELS[c['model']]['name'].lower()} deployment. "
                f"Correct is: {SAYS[p['key']][FACTS[p['key']][c['model']]]}")

    def _question_view(self, c: dict, topic: str) -> dict:
        q = c["questions"][topic]
        state = self._state(c, topic)
        entry = self.library.get(q["sent"] or q["entry"])
        blocked = state in BLOCKED or state == "recall"
        replacement = self._approved_for(topic, c["model"]) if blocked else None
        r = self._request(c["id"], topic)
        broken = self._broken_promise(c, topic)
        return {"topic": topic, "name": name(topic), "question": TOPICS[topic][1], "team": TOPICS[topic][3],
                "state": state, "answer": entry["text"] if entry and not r else "",
                "approved": f"{entry['approved'].day} {entry['approved']:%b %Y}" if entry else "",
                "false_claims": false_claims(entry["claims"], c["model"]) if entry and blocked else [],
                "replacement": replacement["text"] if replacement else "",
                "request_id": r["id"] if r else None,
                "promise": {"broken": bool(broken), "text": broken}}

    def _summary(self, c: dict) -> dict:
        late = self._late(self.queue)
        return {"id": c["id"], "name": c["name"], "kind": c["kind"], "model": MODELS[c["model"]]["name"],
                "review": day(c["review"]), "review_name": c["review_name"], "review_passed": c["review"] < self.today,
                "total": len(c["questions"]), "blocked": len(self._topics_in(c, *BLOCKED)),
                "untrue": len(self._topics_in(c, "untrue")), "recall": len(self._topics_in(c, "recall")),
                "ready": len(self._topics_in(c, "ready")), "waiting": len(self._topics_in(c, "waiting")),
                "sent": len(self._topics_in(c, "sent")),
                "late": sum(r["customer"] == c["id"] and r["id"] in late for r in self.queue),
                "fails": self._failing(c, c["model"])}

    def _queue_view(self) -> list[dict]:
        finish, late = schedule(self.queue, self.today), self._late(self.queue)
        return [{"id": r["id"], "team": r["team"], "topic": r["topic"], "name": name(r["topic"]),
                 "customer_id": r["customer"], "customer": self.customers[r["customer"]]["name"],
                 "model": MODELS[self.customers[r["customer"]]["model"]]["name"], "left": r["left"],
                 "finish": day(finish[r["id"]]), "needed": day(self._needed_by(r)), "late": r["id"] in late,
                 "escalated": r["escalated"]}
                for r in sorted(self.queue, key=lambda r: r["team"])]

    def view(self, cid: str) -> dict:
        c = self.customer(cid)
        rules = [{"id": r, "text": RULES[r][0], "by": v["by"], "on": v["on"]} for r, v in c["rules"].items()]
        return {"today": day(self.today), "library": len(self.library),
                "customers": [self._summary(x) for x in sorted(self.customers.values(), key=lambda x: x["review"])],
                "customer": {**self._summary(c), "model_id": c["model"], "rules": rules,
                             "fit": fit([r["id"] for r in rules if r["on"]]),
                             "questions": [self._question_view(c, t) for t in c["questions"]],
                             "letters": c["letters"]},
                "queue": self._queue_view()}

    # --- acting ---

    @staticmethod
    def _needs(topic: str, model: str) -> tuple:
        return (topic, *(FACTS[k][model] for k in TOPICS[topic][2]))

    def _route(self, c: dict, topic: str) -> None:
        self.queue.append({"id": self.next_id, "customer": c["id"], "topic": topic, "team": TOPICS[topic][3],
                           "needs": self._needs(topic, c["model"]), "left": TOPICS[topic][4], "escalated": False})
        self.next_id += 1

    def fix(self, cid: str, topic: str | None = None) -> str:
        c = self.customer(cid)
        if topic is not None and topic not in c["questions"]:
            raise Unknown("No such question")
        todo = [t for t in self._topics_in(c, *BLOCKED) if topic in (None, t)]
        if not todo:
            raise Refused("Nothing to fix here.")
        swapped, routed = 0, []
        for t in todo:
            entry = self._approved_for(t, c["model"])
            if entry:
                c["questions"][t]["entry"] = entry["id"]
                swapped += 1
            else:
                self._route(c, t)
                routed.append(f"{name(t)} to {TOPICS[t][3]}")
        parts = []
        if swapped:
            parts.append(f"{count(swapped, 'draft')} replaced with an approved answer that is true for "
                         f"{MODELS[c['model']]['name']}.")
        if routed:
            parts.append(f"No approved answer exists for {len(routed)}, so routed: {', '.join(routed)}.")
        return " ".join(parts)

    def _follow_ups(self, c: dict) -> list[dict]:
        finish = schedule(self.queue, self.today)
        return [{"topic": name(r["topic"]), "date": day(add_workdays(finish[r["id"]], 1))}
                for r in self.queue if r["customer"] == c["id"]]

    def _letter(self, c: dict, kind: str, topics: list[str], withdrawn: list[dict]) -> None:
        promises = []
        for t in topics:
            if p := self._broken_promise(c, t):
                promises.append(p)
                c["promises"][t]["taken_back"] = True
        answers = [{"topic": name(t), "question": TOPICS[t][1],
                    "answer": self.library[c["questions"][t]["sent"]]["text"]} for t in topics]
        c["letters"].insert(0, {"kind": kind, "day": day(self.today), "model": MODELS[c["model"]]["name"],
                                "answers": answers, "withdrawn": withdrawn, "promises": promises,
                                "follow": self._follow_ups(c)})

    def send(self, cid: str) -> str:
        c = self.customer(cid)
        model = MODELS[c["model"]]["name"]
        if fails := self._failing(c, c["model"]):
            raise Refused(f"Not sent. {model} breaks a rule the customer set: {fails[0]['rule']}.")
        if recall := self._topics_in(c, "recall"):
            raise Refused(f"Not sent. First correct {count(len(recall), 'answer')} you already sent.")
        if blocked := self._topics_in(c, *BLOCKED):
            raise Refused(f"Not sent. {count(len(blocked), 'draft')} cannot go to {c['name']}: "
                          f"{', '.join(name(t) for t in blocked)}.")
        ready = self._topics_in(c, "ready")
        if not ready:
            raise Refused("No new answer is ready to send.")
        for t in ready:
            c["questions"][t]["sent"] = c["questions"][t]["entry"]
        self._letter(c, "Reply", ready, [])
        follow = len(c["letters"][0]["follow"])
        return f"{count(len(ready), 'answer')} sent to {c['name']}." + (f" {follow} to follow, each with a date."
                                                                        if follow else " Nothing is open.")

    def set_rule(self, cid: str, rule: str, on: bool) -> str:
        c = self.customer(cid)
        if rule not in c["rules"]:
            raise Unknown("This customer has no such rule")
        c["rules"][rule]["on"] = on
        model = MODELS[c["model"]]["name"]
        verdict = f"{model} no longer passes." if self._failing(c, c["model"]) else f"{model} passes."
        return f"Rule {'added' if on else 'removed'}: {RULES[rule][0]}. {verdict}"

    def move(self, cid: str, model: str) -> str:
        c = self.customer(cid)
        if model == c["model"]:
            raise Refused(f"{c['name']} is already on {MODELS[model]['name']}.")
        if fails := self._failing(c, model):
            raise Refused(f"{MODELS[model]['name']} breaks a rule the customer set: {fails[0]['rule']}.")
        c["model"] = model
        for r in [r for r in self.queue if r["customer"] == cid]:
            if r["needs"] == self._needs(r["topic"], model):
                continue
            if entry := self._approved_for(r["topic"], model):
                self.queue.remove(r)
                c["questions"][r["topic"]]["entry"] = entry["id"]
            else:
                r["needs"], r["left"] = self._needs(r["topic"], model), TOPICS[r["topic"]][4]
        recall = self._topics_in(c, "recall")
        text = f"{c['name']} moved to {MODELS[model]['name']}."
        sent = sum(q["sent"] is not None for q in c["questions"].values())
        if recall:
            text += f" {len(recall)} of the {sent} answers already sent are no longer true."
        return text

    def correct(self, cid: str) -> str:
        c = self.customer(cid)
        recall = self._topics_in(c, "recall")
        if not recall:
            raise Refused("Every answer already sent is still true.")
        if self._failing(c, c["model"]):
            raise Refused(f"{MODELS[c['model']]['name']} breaks a rule the customer set. Pick the deployment first.")
        replaced, withdrawn = [], []
        for t in recall:
            q = c["questions"][t]
            if entry := self._approved_for(t, c["model"]):
                q["entry"] = q["sent"] = entry["id"]
                replaced.append(t)
            else:
                withdrawn.append({"topic": name(t), "answer": self.library[q["sent"]]["text"]})
                q["sent"] = None
                self._route(c, t)
        self._letter(c, "Correction", replaced, withdrawn)
        text = f"Correction sent: {count(len(replaced), 'answer')} replaced"
        if withdrawn:
            text += (f", {len(withdrawn)} withdrawn because no approved answer exists yet. "
                     f"The owning team has the request")
        return text + "."

    def _find(self, request_id: int) -> dict:
        r = next((r for r in self.queue if r["id"] == request_id), None)
        if not r:
            raise Unknown("No such request")
        return r

    def put_first(self, request_id: int) -> str:
        r = self._find(request_id)
        if hurt := self._made_late_by_first(r):
            who = ", ".join(f"{self.customers[x['customer']]['name']} ({name(x['topic'])})" for x in hurt)
            raise Refused(f"Not moved. Putting this first makes another request late: {who}. Escalate instead.")
        self.queue = self._reordered(r)
        return (f"{name(r['topic'])} for {self.customers[r['customer']]['name']} is now first for {r['team']}. "
                f"{self._outcome(r)}")

    def _outcome(self, r: dict) -> str:
        finish = schedule(self.queue, self.today)[r["id"]]
        return f"Done {day(finish)}, {'still late' if r['id'] in self._late(self.queue) else 'in time'}."

    def escalate(self, request_id: int) -> str:
        r = self._find(request_id)
        if r["id"] not in self._late(self.queue):
            raise Refused("No need to escalate: this request is on time.")
        if any(x["escalated"] and x["team"] == r["team"] for x in self.queue):
            raise Refused(f"{r['team']} already has one escalated request. A team can take one at a time.")
        r["escalated"] = True
        return f"A second person in {r['team']} takes {name(r['topic'])} now. {self._outcome(r)}"

    def next_day(self) -> str:
        if self.today >= LAST_DAY:
            raise Refused("The sample ends here. Press Reset sample data to start again.")
        finished = work_day(self.queue)
        done = self.today
        self.today = add_workdays(self.today, 1)
        messages = [self._deliver(r, done) for r in finished if r in self.queue]
        return f"It is {day(self.today)}. " + (" ".join(messages) or "No team finished an answer.")

    def _deliver(self, r: dict, done: date) -> str:
        topic, model = r["topic"], self.customers[r["customer"]]["model"]
        claims = {k: FACTS[k][model] for k in TOPICS[topic][2]}
        entry = {"id": f"{topic}-{r['id']}", "topic": topic, "claims": claims, "approved": done,
                 "text": " ".join(SAYS[k][code] for k, code in claims.items())}
        self.library[entry["id"]] = entry
        served = [x for x in self.queue if x["topic"] == topic
                  and self._usable(entry, self.customers[x["customer"]]["model"])]
        for x in served:
            self.queue.remove(x)
            self.customers[x["customer"]]["questions"][topic]["entry"] = entry["id"]
        who = " and ".join(self.customers[x["customer"]]["name"] for x in served)
        waiting = sum(self._state(c, topic) in BLOCKED and self._usable(entry, c["model"])
                      for c in self.customers.values() if topic in c["questions"])
        reuse = f" It also fits {count(waiting, 'other customer')} with the same question." if waiting else ""
        return f"{r['team']} finished {name(topic)} for {who}.{reuse}"
