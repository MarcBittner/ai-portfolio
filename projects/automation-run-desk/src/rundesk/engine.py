"""One inbound message goes through the workflow. The CRM and the outbox are stand-ins held in memory."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

MAX_ATTEMPTS = 4
MAX_RUNS = 40
FIELDS = ("name", "email", "message")

SAMPLES = [
    {"label": "Where is my order", "name": "Dana Reyes", "email": "dana@example.com",
     "message": "Hi, where is my order #48213? It was due on Monday."},
    {"label": "Refund request", "name": "Omar Haddad", "email": "omar@example.com",
     "message": "The lamp from order #47990 arrived cracked. I would like a refund."},
    {"label": "Wholesale lead", "name": "Priya Nair", "email": "priya@example.org",
     "message": "We run three gift stores and want wholesale pricing for 200 candle sets."},
    {"label": "Product question", "name": "Lee Park", "email": "lee@example.com",
     "message": "Is the oak shelf available in a smaller size?"},
    {"label": "Unclear message", "name": "Sam Cole", "email": "sam@example.com",
     "message": "Following up on the thing we talked about."},
]

# kind: (words that count, owner, priority, hand minutes, needs approval)
KINDS = {
    "refund": (r"refund|money back|cracked|broken|damaged|return", "Support lead", "high", 9, True),
    "wholesale": (r"wholesale|bulk|stores?\b|reseller|quote for \d+", "Sales", "high", 12, True),
    "order_status": (r"where is|tracking|shipped|delivery|order status|arrive", "Support", "normal", 6, False),
    "product": (r"size|colou?r|available|in stock|material|fit\b", "Support", "normal", 5, True),
}
LABELS = {"refund": "Refund or damage", "wholesale": "Wholesale lead", "order_status": "Order status",
          "product": "Product question", "unknown": "Not sure"}

FAULTS = {
    "none": "Nothing is wrong",
    "duplicate": "The form delivers the same message twice",
    "rate_limit": "The CRM says slow down (HTTP 429)",
    "crm_down": "The CRM is down",
    "renamed_field": "Someone renamed the email field in the form",
}


def classify(message: str) -> tuple[str, int]:
    low = message.lower()
    hits = {k: len(re.findall(v[0], low)) for k, v in KINDS.items()}
    best = max(hits, key=hits.get)
    if not hits[best]:
        return "unknown", 0
    total = sum(hits.values())
    return best, round(100 * hits[best] / total)


def draft_reply(kind: str, name: str, order: str) -> str:
    first = name.split()[0]
    ref = f" {order}" if order else ""
    return {
        "order_status": f"Hi {first}, order{ref} left our warehouse. The tracking link is on its way to you.",
        "refund": f"Hi {first}, sorry about order{ref}. We can refund or replace it. Which would you like?",
        "wholesale": f"Hi {first}, thank you for asking about wholesale. Could we set up a 20 minute call this week?",
        "product": f"Hi {first}, thanks for the question. We are checking the sizes and stock and will confirm today.",
    }[kind]


@dataclass
class Run:
    id: str
    payload: dict
    status: str = "running"
    kind: str = "unknown"
    confidence: int = 0
    owner: str = ""
    priority: str = ""
    reply: str = ""
    crm: str = ""
    retries: int = 0
    seconds: int = 0
    log: list[dict] = field(default_factory=list)

    def note(self, step: str, text: str, state: str = "ok") -> None:
        self.log.append({"step": step, "text": text, "state": state, "t": self.seconds})


class Desk:
    def __init__(self) -> None:
        self.runs: dict[str, Run] = {}
        self.contacts: dict[str, dict] = {}
        self.sent: list[dict] = []
        self.mapping = {f: f for f in FIELDS}
        self.duplicates = 0
        self.count = 0
        self.rate_limits = 0
        self.crm_down = False

    def submit(self, name: str, email: str, message: str, fault: str = "none") -> Run:
        if fault not in FAULTS:
            raise ValueError(f"fault: unknown value '{fault}'")
        if len(self.runs) >= MAX_RUNS:
            raise ValueError("runs: this visit is full. Press Start over.")
        self.count += 1
        payload = {"name": name, "email": email, "message": message}
        if fault == "renamed_field":
            payload["email_address"] = payload.pop("email")
        self.rate_limits = 2 if fault == "rate_limit" else 0
        self.crm_down = fault == "crm_down"
        event_id = f"msg-{self.count:03d}"
        run = self.deliver(event_id, payload)
        if fault == "duplicate":
            self.deliver(event_id, payload)
        return run

    def deliver(self, event_id: str, payload: dict) -> Run:
        if event_id in self.runs:
            run = self.runs[event_id]
            self.duplicates += 1
            run.note("Receive", f"{event_id} arrived again. Ignored: no second CRM record, no second reply.", "skip")
            return run
        run = Run(event_id, payload)
        self.runs[event_id] = run
        run.note("Receive", f"{event_id} received from the web form.")
        self._advance(run)
        return run

    def _advance(self, run: Run) -> None:
        run.status = "running"
        missing = [f for f in FIELDS if not str(run.payload.get(self.mapping[f], "")).strip()]
        if missing:
            run.status = "failed"
            run.note("Map fields", f"No '{self.mapping[missing[0]]}' in the message. It has: {', '.join(run.payload)}.", "fail")
            return
        name, email, message = (str(run.payload[self.mapping[f]]).strip() for f in FIELDS)
        run.note("Map fields", "Name, email and message found.")
        run.kind, run.confidence = classify(message)
        if run.kind == "unknown":
            run.status, run.owner, run.priority = "needs_person", "Support", "normal"
            run.note("Sort", "No rule matched. Sent to a person with no drafted reply.", "hold")
        else:
            _, run.owner, run.priority, _, approval = KINDS[run.kind]
            run.note("Sort", f"{LABELS[run.kind]}, {run.confidence}% of matched words.")
        if not self._upsert(run, name, email.lower()):
            return
        if run.kind == "unknown":
            return
        run.note("Route", f"Assigned to {run.owner}, {run.priority} priority.")
        order = m.group(0) if (m := re.search(r"#\d{4,8}", message)) else ""
        run.reply = draft_reply(run.kind, name, order)
        run.note("Draft", "Reply drafted from a template.")
        if approval or not order or run.confidence < 60:
            run.status = "waiting"
            run.note("Approve", "Held until a person approves it.", "hold")
        else:
            self._send(run, email)

    def _upsert(self, run: Run, name: str, email: str) -> bool:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            if self.rate_limits:
                self.rate_limits -= 1
                wait = 2 ** attempt
                run.retries += 1
                run.seconds += wait
                run.note("CRM", f"429 slow down. Waited {wait} s (simulated), try {attempt + 1} next.", "retry")
                continue
            if self.crm_down:
                run.retries += 1
                run.seconds += 2 ** attempt
                run.note("CRM", f"503 no answer (try {attempt} of {MAX_ATTEMPTS}).", "retry")
                continue
            known = email in self.contacts
            record = self.contacts.setdefault(email, {"email": email, "name": name, "messages": 0})
            record["messages"] += 1
            record["last_topic"] = LABELS[run.kind]
            run.crm = "updated" if known else "created"
            run.note("CRM", f"Contact {run.crm}: {email}.")
            return True
        run.status = "failed"
        run.note("CRM", "Gave up after 4 tries. The message is kept so it can be replayed.", "fail")
        return False

    def _send(self, run: Run, email: str) -> None:
        self.sent.append({"to": email, "run": run.id, "text": run.reply})
        run.status = "completed"
        run.note("Send", f"Reply sent to {email} (pretend outbox).")

    def decide(self, run_id: str, approve: bool) -> Run:
        run = self._get(run_id)
        if run.status != "waiting":
            raise ValueError("run: it is not waiting for approval")
        if approve:
            run.note("Approve", "A person approved the reply.")
            self._send(run, str(run.payload[self.mapping["email"]]).strip().lower())
        else:
            run.status = "needs_person"
            run.note("Approve", "Declined. Nothing was sent; it stays with the owner.", "hold")
        return run

    def replay(self, run_id: str, fix_mapping: bool = False) -> Run:
        run = self._get(run_id)
        if run.status != "failed":
            raise ValueError("run: only a failed run can be replayed")
        self.crm_down, self.rate_limits = False, 0
        if fix_mapping and "email_address" in run.payload:
            self.mapping["email"] = "email_address"
            run.note("Fix", "Mapping changed: email now reads 'email_address'.")
        run.note("Replay", "Run again with the same message id.")
        # A later message may use the old field name again.
        try:
            self._advance(run)
        finally:
            self.mapping["email"] = "email"
        return run

    def _get(self, run_id: str) -> Run:
        if run_id not in self.runs:
            raise ValueError("run: no such run in this visit")
        return self.runs[run_id]

    def view(self) -> dict:
        runs = list(self.runs.values())
        done = [r for r in runs if r.status == "completed"]
        return {
            "runs": [asdict(r) | {"label": "Not sorted" if r.kind == "unknown" and r.status == "failed" else LABELS[r.kind], "fixable": "email_address" in r.payload} for r in reversed(runs)],
            "contacts": list(self.contacts.values()),
            "totals": {
                "runs": len(runs),
                "sent": len(self.sent),
                "waiting": sum(r.status == "waiting" for r in runs),
                "failed": sum(r.status == "failed" for r in runs),
                "retries": sum(r.retries for r in runs),
                "duplicates": self.duplicates,
                "minutes_saved": sum(KINDS[r.kind][3] for r in done),
            },
        }
