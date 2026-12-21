"""Synthetic source data: a member and opportunity catalogue plus click events. Seeded, so every run is identical."""

import random

TAGS = {
    "data-platform": "lakehouse pipelines warehouse ingestion modelling",
    "ml": "machine learning models training features ranking",
    "genai": "generative AI LLM prompts retrieval agents",
    "leadership": "strategy mentoring team architecture roadmap",
    "analytics": "dashboards metrics SQL experimentation reporting",
    "streaming": "Kafka event streams real-time processing",
    "security": "governance privacy access control compliance",
    "product": "product discovery users roadmap personalization",
}
KINDS = {"role": "Open role", "event": "Live session", "mentor": "Mentor", "project": "Project"}
ACTIONS = {"view": 1, "save": 2, "apply": 3}
PERSONAS = [("data-platform", "streaming"), ("ml", "genai"), ("leadership", "product"), ("analytics", "security")]
N_USERS = 40
PER_USER = 14


def items() -> list[dict]:
    rnd = random.Random(5)
    tags = list(TAGS)
    out = []
    for i in range(1, 33):
        pair = rnd.sample(tags, 2)
        kind = list(KINDS)[i % 4]
        out.append({"id": f"O{i:02d}", "kind": kind, "tags": pair,
                    "title": f"{KINDS[kind]} {i:02d}: {pair[0].replace('-', ' ')} and {pair[1].replace('-', ' ')}",
                    "text": f"{KINDS[kind]} about {TAGS[pair[0]]} and {TAGS[pair[1]]}."})
    return out


def users() -> list[dict]:
    return [{"id": f"U{i:03d}", "persona": i % len(PERSONAS)} for i in range(1, N_USERS + 1)]


def _all_events() -> list[dict]:
    rnd = random.Random(21)
    its = items()
    rows, n = [], 0
    for u in users():
        likes = PERSONAS[u["persona"]]
        pref = [o for o in its if set(o["tags"]) & set(likes)]
        for k in range(PER_USER):
            o = rnd.choice(pref) if rnd.random() < 0.8 else rnd.choice(its)
            n += 1
            rows.append({"event_id": f"E{n:05d}", "user_id": u["id"], "item_id": o["id"],
                         "action": rnd.choices(list(ACTIONS), [6, 3, 1])[0], "ts": k, "batch": 1 if k < 8 else 2})
    return rows


def events(batch: int) -> list[dict]:
    """Batch 1 is the first 8 events of each member; batch 2 is the rest plus re-sent and broken rows."""
    rows = _all_events()
    first = [r for r in rows if r["batch"] == 1]
    second = [r for r in rows if r["batch"] == 2]
    if batch == 1:
        return first + [{"event_id": "E90001", "user_id": None, "item_id": "O01", "action": "view", "ts": 0, "batch": 1},
                        {"event_id": "E90002", "user_id": "U001", "item_id": "O99", "action": "view", "ts": 0, "batch": 1}]
    return second + [dict(first[0], batch=2), dict(first[1], batch=2), dict(first[2], batch=2),
                     {"event_id": "E90003", "user_id": "U002", "item_id": "O03", "action": "teleport", "ts": 9, "batch": 2},
                     {"event_id": "E90004", "user_id": "U777", "item_id": "O04", "action": "view", "ts": 9, "batch": 2}]


DOCS = [
    ("Data contracts", "Every source publishes a data contract: column names, types, allowed values and an owner. Bronze keeps rows exactly as they arrived. Rows that break the contract are moved to quarantine with a reason instead of being dropped, so a data owner can fix the source."),
    ("Lakehouse layers", "Bronze holds raw events, silver holds validated and de-duplicated events, gold holds business tables such as popularity, co-occurrence and member tag affinity. Gold tables are rebuilt from silver with SQL, so a recommendation can always be traced back to the events behind it."),
    ("Feature freshness", "Serving features are read from gold tables rebuilt after each incremental batch. A batch that is late or empty must not silently serve stale recommendations: show the batch number and row counts next to every result."),
    ("Cold start", "A new member has no events, so collaborative signals are empty. Fall back to popularity and say so. After two or three events the content signal, which uses the tags of items the member touched, takes over before co-occurrence has enough data."),
    ("Hybrid ranking", "Combine three normalised signals: item to item co-occurrence from members with similar histories, tag affinity from the member's own actions, and popularity. Keep the weights in one place and return the reason for each recommended item."),
    ("Offline evaluation", "Hold out each member's last event, rebuild gold from the rest and measure hit rate at five against a popularity baseline. A change to the ranking ships only if the hit rate does not fall."),
    ("Retrieval and chunking", "For retrieval over documents use short passages of one idea each, store a vector for every passage, return the top few with their titles, and make the model answer only from those passages. Show the passages so the answer can be checked."),
    ("Vector index choice", "A small corpus fits an exact nearest-neighbour scan. Move to an approximate index such as HNSW in a vector database only when the scan latency matters, and keep the embedding model and the index versioned together."),
    ("Agent tool permissions", "An agent gets a short list of reviewed tools: recommend, run a reviewed read-only SQL question, search the playbook. It never writes SQL itself, and every call is logged with its inputs so a reviewer can replay it."),
    ("Privacy and access", "Member identifiers are pseudonymous in the lakehouse. Gold tables hold aggregates; raw events are readable only by the data team. Retrieval results are filtered by the caller's access before they reach the model."),
    ("Streaming ingestion", "Events arrive through a stream such as Kafka and land in bronze in micro-batches. Each event carries a unique id so a re-sent batch is de-duplicated in silver and never counted twice."),
    ("Cost control", "Cache every model answer by its inputs, keep prompts short, and route small questions to a small model. Metrics, recommendations and checks never depend on the model being available."),
]
