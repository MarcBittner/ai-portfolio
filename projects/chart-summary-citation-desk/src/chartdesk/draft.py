"""The model's draft: prompt, parser. The model only proposes; verify.check decides what is shown."""

import re

from chartdesk import charts

SYSTEM = ("You prepare a doctor for a visit. Write at most 5 short bullet lines about this patient: "
          "problems, current medications, allergies. End every line with the chart line it came from, "
          "like [L3]. Use only the chart. No headings.")
MEDS = re.compile(r"\b(taking|takes|medication|started|continue|increased|current)\b|\d+\s?(mg|mcg)", re.I)


def build_prompt(pid: str) -> tuple[str, str]:
    body = "\n".join(f"[{ln['id']}] {ln['date']} {ln['source']}: {ln['text']}" for ln in charts.lines(pid))
    return SYSTEM, f"Patient chart:\n{body}"


def parse(text: str) -> list[dict]:
    from chartdesk.summarize import DRUGS, _has

    claims = []
    for raw in text.splitlines():
        line = raw.strip().lstrip("-*•0123456789.) ").strip()
        if not line or line.endswith(":"):
            continue
        cites = list(dict.fromkeys(f"L{n}" for group in re.findall(r"\[([^\]]*)\]", line)
                                   for n in re.findall(r"L(\d+)", group)))
        body = re.sub(r"\s*\[[^\]]*\]", "", line).strip(" .;,")
        if not body:
            continue
        meds = any(_has(d, body) for d in DRUGS) and (MEDS.search(body) or "allerg" not in body.lower())
        claims.append({"section": "medications" if meds and "allerg" not in body.lower() else "other",
                       "text": body, "cites": cites})
    return claims[:8]
