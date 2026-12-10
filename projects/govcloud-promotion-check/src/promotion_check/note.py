"""Write the change note that goes back to the platform team."""

import re

from . import llm

SYSTEM = ("You are the on-call engineer for a government cloud region. Write a change note to "
          "the platform team: one short line per finding, saying what to change in the shared "
          "templates. Start each line with the finding id like [F2]. Include every finding. "
          "Use only the findings given.")


def _template(result):
    must = [f for f in result["findings"] if f["severity"] == "must"]
    if not must:
        return "The government copy matches staging apart from the differences the region requires."
    lines = "\n".join(f"[{f['id']}] {f['component']} {f['setting']}: {f['why']}" for f in must)
    return f"The release is blocked by {len(must)} required changes.\n{lines}"


def check(text, result):
    """Accept a note only if it covers every required change and cites nothing made up."""
    cited = set(re.findall(r"\bF\d+\b", text or ""))
    must = {f["id"] for f in result["findings"] if f["severity"] == "must"}
    return bool(cited) and must <= cited <= {f["id"] for f in result["findings"]}


def write(result, visitor=""):
    if not result["findings"]:
        return {"text": _template(result), "source": "template", "label": "nothing to report"}
    lines = "\n".join(f"{f['id']} {f['severity']} {f['component']}.{f['setting']}: {f['why']}"
                      for f in result["findings"][:10])
    text, _, label = llm.chat(SYSTEM, lines, visitor=visitor, max_tokens=260, timeout=60,
                              retries=3, wait=10)
    if text and check(text, result):
        return {"text": text.strip(), "source": "model", "label": label}
    if text:
        label = "model note missed or invented a finding, so it was rejected"
    return {"text": _template(result), "source": "template", "label": label}
