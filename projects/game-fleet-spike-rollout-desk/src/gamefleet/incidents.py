"""Seeded incident bundles. Each evidence row has an id the model must cite; `decisive` marks the rows that prove the cause."""

INCIDENTS = [
    {
        "id": "pg-slots", "title": "Lobby errors right after a rollout", "cause": "pg-connections",
        "cause_label": "Postgres connection slots exhausted: surge pods each opened a full connection pool",
        "fix": "Lower the per-pod pool or put a connection pooler in front, then cap rollout surge until the pool is sized",
        "evidence": [
            {"id": "l1", "src": "app", "text": "lobby-7f9 ERROR FATAL: remaining connection slots are reserved for non-replication superuser connections", "decisive": True},
            {"id": "l2", "src": "app", "text": "matchmaker-3c1 WARN retrying db connect attempt=4 pool_size=20", "decisive": False},
            {"id": "m1", "src": "metrics", "text": "pg_stat_activity count 497 of max_connections 500 since 14:02, was 310 at 13:55", "decisive": True},
            {"id": "m2", "src": "metrics", "text": "deploy rollout surge: pods 118 -> 171 between 14:00 and 14:02, pool_size=20 per pod", "decisive": True},
            {"id": "d1", "src": "database", "text": "slow query log: nothing above 200 ms; cpu 38%", "decisive": False},
            {"id": "e1", "src": "edge", "text": "origin 5xx 4.1% from 14:02, request rate flat vs last Tuesday", "decisive": False},
        ],
    },
    {
        "id": "bot-flood", "title": "Lobby creation 40x normal, Redis memory climbing", "cause": "bot-flood",
        "cause_label": "Bot traffic hitting the unauthenticated lobby-create endpoint through one network",
        "fix": "Turn on Turnstile and a per-IP rate limit for lobby-create at the edge, then flush the abandoned lobby keys",
        "evidence": [
            {"id": "e1", "src": "edge", "text": "POST /api/lobby/create 61k req/min, 93% from AS-64500 (3 user agents), challenge not enabled on this path", "decisive": True},
            {"id": "e2", "src": "edge", "text": "player login and game traffic at normal levels", "decisive": False},
            {"id": "m1", "src": "metrics", "text": "redis used_memory 71% -> 94% in 12 min, keys lobby:* up 38x, no matching games started", "decisive": True},
            {"id": "l1", "src": "app", "text": "lobby-2aa INFO created lobby with 0 joiners, ttl 3600s (x 24,000 in the last minute)", "decisive": True},
            {"id": "d1", "src": "database", "text": "connections 210 of 500, replication lag 0.1s", "decisive": False},
            {"id": "l2", "src": "app", "text": "game-91c INFO deploy 4.18.2 completed 3 days ago", "decisive": False},
        ],
    },
    {
        "id": "nats-slow", "title": "Players stuck 'finding match' after a scale-in", "cause": "nats-slow-consumer",
        "cause_label": "Matchmaking subscriber is a NATS slow consumer: messages dropped after pods scaled in",
        "fix": "Raise the subscriber's pending limit, scale matchmaking on queue depth not CPU, and replay the dropped match requests",
        "evidence": [
            {"id": "l1", "src": "app", "text": "matchmaker-b04 ERROR nats: slow consumer, messages dropped 1203 on subject match.request", "decisive": True},
            {"id": "m1", "src": "metrics", "text": "nats consumer matchmaker pending 48,112 and rising; ack rate fell 3x at 20:41", "decisive": True},
            {"id": "m2", "src": "metrics", "text": "matchmaking pods 12 -> 4 at 20:40 (cpu autoscaler), cpu now 90%", "decisive": True},
            {"id": "e1", "src": "edge", "text": "no WAF events, rate limit rules not triggered", "decisive": False},
            {"id": "d1", "src": "database", "text": "all queries under 50 ms, connections 140 of 500", "decisive": False},
            {"id": "l2", "src": "app", "text": "lobby-7f9 INFO player queued for match (x 9,800 in 5 min, 0 matched)", "decisive": False},
        ],
    },
]
BY_ID = {i["id"]: i for i in INCIDENTS}

SIGNATURES = {
    "pg-connections": ("connection slots", "max_connections", "pods 118 -> 171"),
    "bot-flood": ("lobby/create", "ttl 3600s", "challenge not enabled"),
    "nats-slow-consumer": ("slow consumer", "pending", "pods 12 -> 4"),
}


def offline_triage(inc: dict) -> dict:
    sig = SIGNATURES[inc["cause"]]
    hits = [e["id"] for e in inc["evidence"] if any(s in e["text"] for s in sig)]
    cites = " ".join(f"[{h}]" for h in hits)
    return {"text": f"ROOT CAUSE: {inc['cause_label']} {cites}\nNEXT: {inc['fix']}", "cites": hits}


def verify(inc: dict, text: str) -> dict:
    import re
    ids = {e["id"] for e in inc["evidence"]}
    cites = re.findall(r"\[([a-z]\d+)\]", text)
    bad = sorted({c for c in cites if c not in ids})
    decisive = {e["id"] for e in inc["evidence"] if e["decisive"]}
    if not cites:
        return {"valid": False, "reason": "no evidence ids cited", "agrees": False}
    if bad:
        return {"valid": False, "reason": f"cited ids not in the evidence: {', '.join(bad)}", "agrees": False}
    hit = sorted(decisive & set(cites))
    return {"valid": True, "reason": "all cited ids exist in the evidence", "agrees": bool(hit),
            "decisive_cited": hit,
            "agree_note": ("cites evidence that proves the labelled cause" if hit
                           else "cites only evidence that does not prove the labelled cause")}
