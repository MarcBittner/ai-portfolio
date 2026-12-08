import re

from casefile.corpus import DOC_BY_ID
from casefile.index import CaseIndex

INCIDENT_DATE = "2024-03-14"
_TIME = re.compile(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?![\d:])")


def build(idx: CaseIndex) -> list[dict]:
    events = []
    for c in idx.chunks:
        d = DOC_BY_ID[c.doc]
        for m in _TIME.finditer(c.text):
            if c.text[max(0, m.start() - 4):m.start()].lower() == "not ":
                continue
            low = m.group(0) in d.ocr.get("low_confidence", [])
            events.append({
                "date": INCIDENT_DATE,
                "time": f"{int(m.group(1)):02d}:{m.group(2)}",
                "text": c.text[:220],
                "doc": c.doc, "page": c.page,
                "start": c.start + m.start(), "end": c.start + m.end(),
                "superseded_by": idx.superseded_by(c.doc),
                "low_ocr_confidence": low,
            })
    events.sort(key=lambda e: (e["time"], e["doc"], e["start"]))
    return events
