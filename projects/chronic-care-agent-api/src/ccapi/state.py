from __future__ import annotations

import json
import sys
import time
from collections import Counter, deque
from typing import Any

from .fhir_source import ThirdPartyFhir
from .models import Patient, Quarantined, Reading, Review

SOURCE = ThirdPartyFhir()
PATIENTS: dict[str, Patient] = {}
READINGS: dict[str, list[Reading]] = {}
QUARANTINE: dict[str, list[Quarantined]] = {}
REVIEWS: list[Review] = []
AUDIT: deque[dict[str, Any]] = deque(maxlen=200)
COUNTERS: Counter[str] = Counter()


def reset() -> None:
    SOURCE.reset()
    for d in (PATIENTS, READINGS, QUARANTINE):
        d.clear()
    REVIEWS.clear()
    AUDIT.clear()
    COUNTERS.clear()


def event(kind: str, request_id: str = "-", **fields: Any) -> None:
    rec = {"ts": round(time.time(), 3), "event": kind, "request_id": request_id, **fields}
    AUDIT.append(rec)
    COUNTERS[f"events_total{{event=\"{kind}\"}}"] += 1
    print(json.dumps(rec), file=sys.stdout, flush=True)
