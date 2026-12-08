"""The closed set of things that can go wrong, and the plain-words reader that picks one without a model."""

from __future__ import annotations

import re

FAULTS = {
    "none": "A clean cutover: nothing injected.",
    "replica_lag": "The new server is far behind the old one when the write freeze starts.",
    "data_drift": "Something writes straight to the new server before the cutover, so the two copies differ.",
    "straggler_writer": "A job with admin rights keeps writing to the old server after it was set read-only.",
    "no_rollback_path": "Nobody set up replication from the new server back to the old one.",
}

UNKNOWN = "unknown"

_RULES = {
    "replica_lag": r"\b(lag\w*|behind|delay\w*|slow replica|catch(ing)? up|backlog)\b",
    "data_drift": r"(drift|differ\w*|mismatch|(writ\w*|point\w*|connect\w*|sav\w*)[^.?]{0,40}\bnew (db|database|server|one))",
    "straggler_writer": r"((cron|job|script|worker|process|admin|root)[^.?]{0,60}\bold\b|read[- ]?only|still writ\w*|straggl)",
    "no_rollback_path": r"(roll\w* ?back|go(ing)? back|fail ?back|revert|undo|back out|return to the old)",
    "none": r"(happy path|clean (run|cutover)|nothing (goes )?wrong|normal run|baseline)",
}


def read_keywords(worry: str) -> str:
    """One matching rule decides; zero or several means we do not guess."""
    text = worry.lower()
    hits = [name for name, rx in _RULES.items() if re.search(rx, text)]
    return hits[0] if len(hits) == 1 else UNKNOWN
