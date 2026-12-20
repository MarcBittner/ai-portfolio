import math

TICKS = 32
MINUTES = 15


def clock(t: int) -> str:
    m = 8 * 60 + t * MINUTES
    return f"{m // 60:02d}:{m % 60:02d}"


QUEUES = {
    "chat": {"label": "Chat", "per_agent": 5, "sla": 4.0, "base": 16},
    "email": {"label": "Email", "per_agent": 8, "sla": 30.0, "base": 22},
    "phone": {"label": "Phone", "per_agent": 3, "sla": 2.0, "base": 9},
}

POLICY = {
    "phone_min_staff": 3,
    "move_cooldown_ticks": 8,
    "overtime_offers_per_day": 2,
    "auto_donor_wait_fraction": 0.5,
    "auto_moves_per_tick": 2,
}


def forecast(q: str, t: int) -> int:
    base = QUEUES[q]["base"]
    shape = 1 + 0.18 * math.sin((t + (4 if q == "chat" else 0)) / TICKS * 2 * math.pi)
    return round(base * shape)


AGENTS = {
    "priya": {"name": "Priya N.", "skills": ["chat", "email"], "base": "chat"},
    "marcus": {"name": "Marcus L.", "skills": ["chat"], "base": "chat"},
    "lena": {"name": "Lena K.", "skills": ["chat", "phone"], "base": "chat"},
    "tom": {"name": "Tom R.", "skills": ["chat", "email"], "base": "chat"},
    "ravi": {"name": "Ravi S.", "skills": ["email", "chat"], "base": "email"},
    "joan": {"name": "Joan P.", "skills": ["email", "chat"], "base": "email"},
    "kim": {"name": "Kim T.", "skills": ["email"], "base": "email"},
    "dee": {"name": "Dee A.", "skills": ["email", "phone"], "base": "email"},
    "omar": {"name": "Omar H.", "skills": ["phone"], "base": "phone"},
    "ines": {"name": "Ines B.", "skills": ["phone", "chat"], "base": "phone"},
    "wes": {"name": "Wes C.", "skills": ["phone"], "base": "phone"},
    "zoe": {"name": "Zoe M.", "skills": ["phone", "email"], "base": "phone"},
}


SCENARIOS = {
    "chat-surge": {
        "title": "Chat surge after a product email",
        "story": "A marketing email lands at 10:00. Chat traffic jumps by about 60% within 30 minutes while email is quiet.",
        "start": 8,
        "ratios": {"chat": {6: 1.5, **{t: 1.6 for t in range(7, 14)}, 14: 1.4, 15: 1.2}},
        "absent": {},
        "stale": {},
        "watch": "Step back to 09:45: the agent sees one odd interval and waits. At 10:00 it acts.",
    },
    "sick-calls": {
        "title": "Two phone agents call in sick",
        "story": "At 09:00 two of the four phone agents are out. The customer contract needs three on phones.",
        "start": 4,
        "ratios": {},
        "absent": {"omar": 4, "wes": 4},
        "stale": {},
        "watch": "The agent needs two skilled people from other queues and tells you what each move costs.",
    },
    "bad-feed": {
        "title": "The chat feed goes quiet while chat is surging",
        "story": "From 10:00 the chat numbers stop updating, and an email glitch reports five times the real volume for one interval.",
        "start": 11,
        "ratios": {
            "chat": {t: 1.6 for t in range(8, 16)},
        },
        "glitch": {"email": {10: 5.0}},
        "absent": {},
        "stale": {"chat": (8, 15)},
        "watch": "The agent refuses to act on numbers it cannot trust, says so, and asks a person. Keep stepping to see the feed return.",
    },
}


def live_arrivals(scn: str, q: str, t: int) -> int:
    r = SCENARIOS[scn]["ratios"].get(q, {}).get(t, 1.0)
    return round(forecast(q, t) * r)


def observed_arrivals(scn: str, q: str, t: int) -> int | None:
    lo_hi = SCENARIOS[scn]["stale"].get(q)
    if lo_hi and lo_hi[0] <= t <= lo_hi[1]:
        return None
    return round(live_arrivals(scn, q, t) * SCENARIOS[scn].get("glitch", {}).get(q, {}).get(t, 1.0))
