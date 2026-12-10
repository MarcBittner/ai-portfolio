"""Containment is proposed by code, approved by a person, then applied (simulated). State is per browser session."""

from aitriage.cases import build


class Session:
    def __init__(self) -> None:
        self.state: dict[str, str] = {}
        self.audit: list[str] = []

    def act(self, case_id: str, action_id: str, step: str) -> tuple[bool, str]:
        c = next((c for c in build() if c["id"] == case_id), None)
        a = next((a for a in c["actions"] if a["id"] == action_id), None) if c else None
        if not a:
            return False, "no such case or action"
        k = f"{case_id}:{action_id}"
        now = self.state.get(k, "proposed")
        if step == "approve" and now == "proposed":
            self.state[k] = "approved"
        elif step == "reject" and now == "proposed":
            self.state[k] = "rejected"
        elif step == "apply" and now == "approved":
            self.state[k] = "applied (simulated)"
        elif step == "undo" and now.startswith("applied"):
            self.state[k] = "proposed"
        else:
            why = "needs a person's approval first" if step == "apply" and now == "proposed" else f"cannot {step} an action that is {now}"
            self.audit.append(f"REFUSED {step} on {case_id}: {a['text']} ({why})")
            return False, why
        self.audit.append(f"{step} on {case_id}: {a['text']}")
        return True, self.state[k]


SESSIONS: dict[str, Session] = {}


def session(sid: str) -> Session:
    if sid not in SESSIONS:
        if len(SESSIONS) >= 200:
            SESSIONS.pop(next(iter(SESSIONS)))
        SESSIONS[sid] = Session()
    return SESSIONS[sid]
