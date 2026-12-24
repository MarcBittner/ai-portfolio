import re

from .replay import replay, ticket, validate
from .tickets import FIXES

_KINDS = [("site", "SITE"), ("hostname", "HOST"), ("mac", "MAC"), ("ip", "IP"), ("peer", "PEER")]


def _tokens(events):
    """Stable stand-ins, so R&D can still tell two devices apart."""
    mapping, counts = {}, {}
    for event in events:
        for field, label in _KINDS:
            value = event.get(field)
            if value and value not in mapping:
                counts[label] = counts.get(label, 0) + 1
                mapping[value] = f"{label}-{counts[label]}"
    return mapping


def _scrub(text, mapping):
    pattern = "|".join(re.escape(v) for v in sorted(mapping, key=len, reverse=True))
    return re.sub(rf"(?<![\w.])(?:{pattern})(?![\w]|\.\d)", lambda m: mapping[m.group(0)], text)


def build(ticket_id, fixes, redact):
    item = ticket(ticket_id)
    before, after, suite = replay(ticket_id, []), replay(ticket_id, fixes), validate(fixes)
    broken = [c for c in before["checks"] if not c["passed"]]
    lines = [f"# {item['id']}: {item['title']}", "", "## Customer report", item["report"],
             "", f"Expected: {item['expected']}", "", "## Reproduction",
             f"Replayed {len(before['steps'])} captured deliveries in staging against the current build."]
    if before["first_divergence"]:
        step = before["steps"][before["first_divergence"] - 1]
        lines += [f"First wrong state at delivery {step['seq']}:", "", "```", step["log"], "```"]
    lines += ["", "## Evidence"]
    for check in broken:
        lines += [f"Failed check: {check['name']}", "", "```sql", check["sql"], "```", ""]
        lines += ["- " + ", ".join(f"{k}={v}" for k, v in row.items()) for row in check["rows"]]
    lines += ["", "## Consumer log", "```", *[s["log"] for s in before["steps"]], "```", "", "## Proposed change"]
    lines += [f"- {FIXES[f]}" for f in sorted(fixes)] or ["- None selected yet."]
    fixed = bool(fixes) and all(c["passed"] for c in after["checks"])
    lines += ["", "## Validation",
              f"This ticket with the change: {'passes' if fixed else 'still fails'}."]
    lines += [f"- {r['ticket']}: {'pass' if r['passed'] else 'fail (' + '; '.join(r['failed']) + ')'}"
              for r in suite["rows"]]
    text = "\n".join(lines) + "\n"
    mapping = _tokens(item["events"])
    if redact:
        text = _scrub(text, mapping)
    remaining = sorted(v for v in mapping if re.search(rf"(?<![\w.]){re.escape(v)}(?![\w]|\.\d)", text))
    return {"markdown": text, "identifiers_total": len(mapping), "identifiers_in_report": len(remaining)}
