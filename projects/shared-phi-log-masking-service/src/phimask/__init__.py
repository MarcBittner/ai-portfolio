"""Client for the shared PHI log masking service. Standard library only."""

import json
import logging
import traceback
import urllib.request

WITHHELD = "[log line withheld: masking service unavailable]"


def mask(url: str, team: str, lines: list[str], timeout: float = 2.0) -> list[str]:
    body = json.dumps({"team": team, "lines": lines}).encode()
    req = urllib.request.Request(f"{url.rstrip('/')}/v1/mask", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        out = json.load(res)["lines"]
    if len(out) != len(lines):
        raise ValueError("masking service returned the wrong number of lines")
    return out


class MaskingFilter(logging.Filter):
    """Attach to a handler. Fails closed: an unmasked line is never passed on."""

    def __init__(self, url: str, team: str, timeout: float = 2.0):
        super().__init__()
        self.url, self.team, self.timeout = url, team, timeout

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            text = record.getMessage()
            # Tracebacks and stack text carry request values too.
            if record.exc_info:
                text += "\n" + "".join(traceback.format_exception(*record.exc_info)).rstrip()
            elif record.exc_text:
                text += "\n" + record.exc_text
            if record.stack_info:
                text += "\n" + record.stack_info
            record.msg = mask(self.url, self.team, [text], self.timeout)[0]
        except Exception:
            record.msg = WITHHELD
        record.args = ()
        record.exc_info = record.exc_text = record.stack_info = None
        return True
