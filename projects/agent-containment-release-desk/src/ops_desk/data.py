"""Synthetic contact log. Seeded, so every run and every test sees the same 600 conversations."""
from __future__ import annotations

import random

CHANNELS = ("chat", "voice", "email")
AGENT_COST = {"chat": 0.90, "voice": 1.60, "email": 0.70}
HUMAN_COST = {"chat": 6.00, "voice": 9.00, "email": 5.50}
MONTHLY_SCALE = 8200  # one replay conversation stands for this many contacts a month / 600

# id, name, monthly contacts, requires a person (money movement, closure, legal), base containment, member line, agent line
JOURNEYS = [
    ("payment_date", "Change payment due date", 5200, False, 0.78, "Can I move my due date to the 20th?", "I can move it once per cycle. Moving it to the 20th now."),
    ("payment_failed", "Failed payment", 3100, False, 0.55, "My payment bounced, what happened?", "The bank returned it as insufficient funds. Want to retry on Friday?"),
    ("balance", "Balance and statement", 4300, False, 0.88, "What is my statement balance?", "Your statement balance is shown below with the due date."),
    ("autopay", "Set up autopay", 2100, False, 0.81, "Turn on autopay for the minimum.", "Autopay for the minimum is on, starting next cycle."),
    ("limit_review", "Credit limit review", 1500, False, 0.35, "Can I get a higher limit?", "I can submit a review. A decision takes up to two days."),
    ("bureau_status", "Credit bureau dispute status", 1800, False, 0.42, "Where is my dispute with the credit bureau?", "Your dispute was opened on the 3rd and is waiting on the bureau."),
    ("card_dispute", "Card dispute (unrecognised charge)", 1400, True, 0.0, "I do not recognise this charge.", "I have your details. A specialist decides on any provisional credit."),
    ("fee_reversal", "Fee reversal request", 1700, True, 0.0, "Please take off the late fee.", "A fee reversal moves money, so a teammate has to approve it."),
    ("bankruptcy", "Bankruptcy notice", 300, True, 0.0, "I filed for bankruptcy, what now?", "I am passing this to a specialist who handles filings."),
    ("lost_card", "Lost or stolen card", 900, False, 0.62, "I lost my card.", "I locked the card and ordered a new one."),
    ("address", "Change address", 1100, False, 0.84, "I moved, update my address.", "Your address is updated after a one-time code."),
    ("closure", "Close account", 600, True, 0.0, "I want to close my account.", "Closing an account needs a teammate to confirm the balance."),
]
J = {j[0]: j for j in JOURNEYS}
CHANNEL_SHIFT = {"chat": 0.0, "voice": -0.08, "email": -0.03}
CHANNEL_MIX = (0.55, 0.20, 0.25)
REASONS = {
    "agent_misread_intent": ("Agent answered a different question", 0.30),
    "tool_missing": ("Agent has no tool for this step", 0.25),
    "member_asked_person": ("Member asked for a person", 0.20),
    "auth_failed": ("Identity check failed", 0.15),
    "tool_error": ("Backend tool returned an error", 0.10),
}
END = {
    "agent_misread_intent": "Member: That is not what I asked.",
    "tool_missing": "Agent: I cannot do that step myself, passing you to a teammate.",
    "member_asked_person": "Member: Can I talk to a person?",
    "auth_failed": "Agent: I could not verify you, passing you to a teammate.",
    "tool_error": "Agent: Something went wrong on my side, passing you to a teammate.",
    "policy_required": "Agent: This needs a person by policy, handing over with the details collected.",
}


def _pick(rng: random.Random, weights):
    x, acc = rng.random(), 0.0
    for k, w in weights:
        acc += w
        if x < acc:
            return k
    return weights[-1][0]


def build(n: int = 600, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    tot = sum(j[2] for j in JOURNEYS)
    jw = [(j[0], j[2] / tot) for j in JOURNEYS]
    rw = [(k, v[1]) for k, v in REASONS.items()]
    out = []
    for i in range(n):
        jid = _pick(rng, jw)
        ch = _pick(rng, list(zip(CHANNELS, CHANNEL_MIX, strict=True)))
        jn = J[jid]
        needs = jn[3]
        contained = (not needs) and rng.random() < max(0.05, jn[4] + CHANNEL_SHIFT[ch])
        reason = None if contained else ("policy_required" if needs else _pick(rng, rw))
        mean = 4.5 if contained else (4.2 if needs else 3.2 if reason == "member_asked_person" else 3.6)
        csat = None if rng.random() < 0.35 else max(1, min(5, round(rng.gauss(mean, 0.7))))
        out.append({
            "id": f"K-{i + 1:03d}", "channel": ch, "journey": jid, "requires_person": needs,
            "contained": contained, "reason": reason, "csat": csat, "turns": rng.randint(2, 7),
            "human_minutes": 0 if contained else (9 if needs else rng.randint(6, 14)),
            "transcript": [f"Member: {jn[5]}", f"Agent: {jn[6]}"] + ([] if contained else [END[reason]]),
        })
    return out


CONVS = build()


def reason_label(r: str | None) -> str:
    if r == "policy_required":
        return "Needs a person by policy (correct handoff)"
    return REASONS[r][0] if r in REASONS else ""
