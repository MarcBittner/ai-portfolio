"""Three invented incidents. Each is played through the simulator and written out as the two files a real one leaves."""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .drain import HEADERS
from .sim import Pool, Stream, simulate

START = 1_766_542_800.0  # 2025-12-24 02:20 UTC


@dataclass(frozen=True)
class Sample:
    id: str
    title: str
    page: str
    pool: Pool
    minutes: int
    spare_gpus: int = 0
    capacity: list[tuple[float, int]] = field(default_factory=list)
    rates: list[tuple[float, dict[str, float]]] = field(default_factory=list)


def _pool(fast: float, hd: float, video: float) -> Pool:
    return Pool(
        [
            Stream("image-fast", "sync", fast, 2.0),
            Stream("image-hd", "sync", hd, 4.0),
            Stream("video-short", "webhook", video, 30.0),
        ],
        gpus=24,
        timeout_s=30,
        attempts=3,
    )


SAMPLES = {
    s.id: s
    for s in [
        Sample(
            "host-back",
            "Lost host is back, queue is not",
            "One of three GPU hosts dropped off for nine minutes. It has been back for a while.",
            _pool(3.6, 1.8, 0.12),
            27,
            8,
            capacity=[(START + 240, 16), (START + 780, 24)],
        ),
        Sample(
            "launch-traffic",
            "Traffic jumped, all hosts healthy",
            "A customer launch raised image traffic. No host is down and nothing was deployed.",
            _pool(3.6, 1.8, 0.12),
            20,
            rates=[(START + 420, {"image-fast": 6.5, "image-hd": 3.2})],
        ),
        Sample(
            "video-batch",
            "Someone sent a big video batch",
            "The queue-depth alert fired on the video pool.",
            Pool([Stream("video-short", "webhook", 0.4, 30.0)], gpus=24, timeout_s=30, attempts=1),
            24,
            rates=[(START + 900, {"video-short": 3.6}), (START + 1080, {"video-short": 0.4})],
        ),
    ]
}


def build(sample: Sample) -> tuple[str, str]:
    """The queue dump and the job log, as text."""
    end = START + sample.minutes * 60
    run = simulate(
        sample.pool,
        start=START,
        minutes=sample.minutes,
        capacity=sample.capacity,
        rates=sample.rates,
        record=True,
        seed=11,
    )
    left = [(j.key, j.attempt, j.model, j.sync, j.published, j.deadline) for j in run.left]
    # A few webhook customers press submit again while their first job still waits.
    hooks = [j for j in left if not j[3] and j[4] < end - 90]
    for key, attempt, model, sync, published, deadline in hooks[::9]:
        again = published + 75
        left.append((key, attempt + 1, model, sync, again, deadline + 75))
        run.events.append(
            {
                "ts": round(again, 3),
                "event": "accepted",
                "key": key,
                "attempt": attempt + 1,
                "model": model,
                "reply": "webhook",
                "deadline": round(deadline + 75, 3),
            }
        )
    left.sort(key=lambda j: j[4])
    run.events.sort(key=lambda e: e["ts"])
    rows = []
    for n, (key, attempt, model, sync, published, deadline) in enumerate(left):
        payload = json.dumps({"input": f"s3://uploads/{key}"})
        rows.append(
            {
                "payload_bytes": len(payload),
                "redelivered": False,
                "exchange": "",
                "routing_key": "inference.jobs",
                "message_count": len(left) - n - 1,
                "properties": {
                    "timestamp": int(published),
                    "message_id": f"{key}:{attempt}",
                    "delivery_mode": 2,
                    "headers": {
                        HEADERS["key"]: key,
                        HEADERS["attempt"]: attempt,
                        HEADERS["deadline"]: round(deadline, 3),
                        HEADERS["model"]: model,
                        HEADERS["reply"]: "sync" if sync else "webhook",
                    },
                },
                "payload": payload,
                "payload_encoding": "string",
            }
        )
    dump = "[" + ",\n".join(json.dumps(r, separators=(",", ":")) for r in rows) + "]\n"
    log = "\n".join(json.dumps(e, separators=(",", ":")) for e in run.events) + "\n"
    return dump, log
