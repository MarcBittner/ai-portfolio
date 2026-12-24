"""Boot and warm-up time from the startup log of one pod."""

import math
import re
from datetime import UTC, datetime

from .manifests import BundleError

STAMP = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:[.,]\d{1,9})?(?:Z|[+-]\d\d:?\d\d)?")
LISTENING = re.compile(
    r"listening (?:on|at)|(?:tomcat|netty|jetty|server|puma|gunicorn) started|uvicorn running|started server"
    r"|accepting connections",
    re.IGNORECASE,
)
WARM = re.compile(r"warm(?:ed|[- ]?up (?:done|complete|finished))|cache (?:loaded|primed|ready)", re.IGNORECASE)


def _time(stamp: str) -> datetime:
    stamp = re.sub(r"[.,](\d+)", lambda m: "." + m.group(1)[:6].ljust(6, "0"), stamp)
    when = datetime.fromisoformat(stamp)
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def read_boot_log(text: str) -> dict:
    first = listening = warm = None
    for line in text.splitlines():
        found = STAMP.search(line)
        if not found:
            continue
        try:
            when = _time(found.group())
        except ValueError:
            continue
        first = first or when
        if listening is None and LISTENING.search(line):
            listening = (when, line.strip())
        elif listening and WARM.search(line):
            warm = (when, line.strip())
    if first is None:
        raise BundleError("No line in this log has a date and time such as 2026-03-02T14:00:01Z.")
    if listening is None:
        raise BundleError('No line says that the server is listening, for example "Listening on :8080".')
    boot = math.ceil((listening[0] - first).total_seconds())
    warmup = math.ceil((warm[0] - listening[0]).total_seconds()) if warm else 0
    if not (0 <= boot <= 900 and 0 <= warmup <= 900):
        raise BundleError("The times in this log are out of order or more than 15 minutes apart.")
    return {
        "boot_s": boot,
        "warm_s": warmup,
        "listening_line": listening[1][:200],
        "warm_line": warm[1][:200] if warm else None,
    }
