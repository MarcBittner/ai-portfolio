"""Synthetic playback events with three seeded faults, and an idempotent ingest store."""

import random

DIMS = ("platform", "sdk", "edge", "rendition", "codec", "customer")
PLATFORMS = {"ios": ["4.1.0", "4.2.0"], "android": ["2.2.0", "2.3.0"], "react-native": ["1.8.0"],
             "flutter": ["0.9.0"]}
EDGES = ["iad-1", "iad-3", "sfo-1", "fra-1"]
RENDITIONS = ["240p", "480p", "720p", "1080p"]
CUSTOMERS = ["social-app", "marketplace", "shop-app", "news-app"]
HOUR = 3600
T0 = 1_700_000_000
SPAN_HOURS = 12

DEPLOYS = [
    {"ts": T0 + 3 * HOUR, "what": "android SDK 2.3.0 released", "dims": {"platform": "android", "sdk": "2.3.0"}},
    {"ts": T0 + 6 * HOUR, "what": "720p transcode ladder changed", "dims": {"rendition": "720p"}},
    {"ts": T0 + 1 * HOUR, "what": "marketplace enabled HEVC for iOS", "dims": {"customer": "marketplace", "codec": "hevc"}},
]


def generate(n: int = 6000, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        platform = rng.choice(list(PLATFORMS))
        e = {
            "id": f"ev{i:05d}",
            "ts": T0 + rng.randrange(SPAN_HOURS * HOUR),
            "platform": platform,
            "sdk": rng.choice(PLATFORMS[platform]),
            "edge": rng.choice(EDGES),
            "rendition": rng.choice(RENDITIONS),
            "codec": "hevc" if rng.random() < 0.3 else "h264",
            "customer": rng.choice(CUSTOMERS),
            "ttff_ms": int(rng.gauss(700, 150)),
            "rebuffer_ms": max(0, int(rng.gauss(120, 80))),
            "error": None,
        }
        if e["platform"] == "android" and e["sdk"] == "2.3.0" and e["ts"] >= DEPLOYS[0]["ts"]:
            e["ttff_ms"] += rng.randrange(1400, 2400)
        if e["rendition"] == "720p" and e["edge"] == "fra-1" and e["ts"] >= DEPLOYS[1]["ts"]:
            e["rebuffer_ms"] += rng.randrange(900, 2200)
        if (e["customer"], e["platform"], e["codec"]) == ("marketplace", "ios", "hevc") and e["ts"] >= DEPLOYS[2]["ts"]:
            e["error"] = "DECODER_UNSUPPORTED" if rng.random() < 0.7 else None
        e["ttff_ms"] = max(120, e["ttff_ms"])
        out.append(e)
    dup = rng.sample(out, n // 30)
    late = rng.sample(out, n // 40)
    for e in late:
        e["late"] = True
    out.extend(dict(e) for e in dup)
    rng.shuffle(out)
    return out


class Store:
    """At-least-once delivery in, exactly-once rows out: the id is the idempotency key."""

    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}
        self.received = 0
        self.duplicates = 0
        self.late = 0
        self.rejected = 0

    def ingest(self, batch: list[dict]) -> dict:
        added = dup = rej = 0
        for e in batch:
            self.received += 1
            if not valid(e):
                rej += 1
                continue
            if e["id"] in self.rows:
                dup += 1
                continue
            if e.get("late"):
                self.late += 1
            self.rows[e["id"]] = e
            added += 1
        self.duplicates += dup
        self.rejected += rej
        return {"added": added, "duplicates": dup, "rejected": rej, "stored": len(self.rows)}

    def stats(self) -> dict:
        return {"received": self.received, "stored": len(self.rows), "duplicates_dropped": self.duplicates,
                "late_accepted": self.late, "rejected": self.rejected}


def valid(e: dict) -> bool:
    try:
        return (isinstance(e["id"], str) and bool(e["id"]) and isinstance(e["ts"], int)
                and isinstance(e["ttff_ms"], int) and e["ttff_ms"] >= 0
                and isinstance(e["rebuffer_ms"], int) and e["rebuffer_ms"] >= 0
                and all(isinstance(e[d], str) for d in DIMS))
    except KeyError:
        return False
