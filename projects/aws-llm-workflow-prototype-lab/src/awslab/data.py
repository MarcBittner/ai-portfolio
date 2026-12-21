"""Synthetic field reports. Deterministic: the same 240 reports on every start."""

import random

SITES = ["North Ridge", "Harbor 4", "Mesa Relay", "Delta Yard", "Cold Springs"]
KINDS = [
    ("Antenna alignment drifted {n} degrees overnight and the link is dropping packets.", 3),
    ("Battery bank reads {n} percent after the outage; generator did not start on first try.", 5),
    ("Door sensor chatter, {n} false alarms since midnight, no entry found on camera.", 1),
    ("Unknown device joined the maintenance network; badge log shows nobody on site.", 5),
    ("Routine check complete, all readings normal, {n} items logged.", 0),
    ("Fan noise on rack {n}; temperature still inside limits.", 1),
    ("Uplink latency doubled for {n} minutes, recovered without action.", 2),
    ("Flooding at the cable vault, water {n} cm deep, pumps running.", 5),
]
N = 240
MALFORMED = {17, 58, 131, 199, 233, 45}
TRANSIENT = {22, 77, 140}


def reports() -> list[dict]:
    rng = random.Random(2026)
    out = []
    for i in range(N):
        text, base = KINDS[rng.randrange(len(KINDS))]
        out.append(
            {
                "id": f"R{i:03d}",
                "site": SITES[rng.randrange(len(SITES))],
                "text": text.format(n=rng.randrange(2, 40)),
                "base": base,
                "malformed": i in MALFORMED,
                "transient": i in TRANSIENT,
            }
        )
    for r in out:
        if r["malformed"]:
            r["text"] = None
    return out
