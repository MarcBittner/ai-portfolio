from __future__ import annotations

QUESTIONS = [
    ("stateful", "Needs state across events (windows, joins, dedup)"),
    ("event_time", "Results must follow event time, with late data handled"),
    ("sub_second", "Needs sub-second end-to-end latency"),
    ("exactly_once", "Needs exactly-once results"),
    ("many_teams", "Several teams will run jobs on it"),
    ("simple_transform", "Only filters, maps or routes records"),
    ("hourly_ok", "Hourly or daily freshness is acceptable"),
]


def decide(traits: dict) -> dict:
    t = {k: bool(traits.get(k)) for k, _ in QUESTIONS}
    pro, con = [], []
    if t["stateful"] and t["event_time"]:
        pro.append("keyed state plus event-time windows and watermarks is what Flink is built for")
    if t["exactly_once"] and t["stateful"]:
        pro.append("checkpointed state with idempotent or transactional sinks gives exactly-once results")
    if t["sub_second"]:
        pro.append("record-at-a-time processing, not micro-batches")
    if t["many_teams"]:
        pro.append("a shared platform needs per-tenant slots, quotas and isolation; worth the platform investment")
    if t["simple_transform"] and not t["stateful"]:
        con.append("stateless routing is cheaper in a consumer library or managed sink connector")
    if t["hourly_ok"] and not t["sub_second"]:
        con.append("hourly freshness is met by batch or warehouse incremental models at far lower operating cost")
    if not t["stateful"] and not t["event_time"]:
        con.append("no state and no event-time logic: Flink's checkpointing and cluster operation buy nothing")
    score = len(pro) - len(con)
    verdict = "use-flink" if score >= 2 else "do-not-use-flink" if score <= -1 else "consider-alternatives"
    return {"verdict": verdict, "for": pro, "against": con}
