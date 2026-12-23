"""What the forward engineer sends back to the product team."""

from collections import Counter
from statistics import median

from .adapters import SOURCES


def field_report(state: dict) -> str:
    lines = ["# Field report", "", f"Exercise minute {state['minute']}. Link now: {state['link']}.", "",
             "## Delivery by source", "",
             "| Source | Delivered | Queued | Rejected | Median wait (min) | Longest wait (min) |",
             "|---|---|---|---|---|---|"]
    for key, source in SOURCES.items():
        mine = [m for m in state["messages"] if m["source"] == key]
        count = Counter(m["status"] for m in mine)
        waits = [m["delivered_minute"] - m["received_minute"] for m in mine if m["status"] == "delivered"]
        lines.append(f"| {source['name']} | {count['delivered']} | {count['queued']} | {count['rejected']} | "
                     f"{f'{median(waits):g}' if waits else '-'} | {max(waits) if waits else '-'} |")
    lines += ["", "## Adapter changes made on site", ""]
    changed = [f"- {SOURCES[k]['name']}: " + ", ".join(f"{f} = {int(v) if isinstance(v, float) and v.is_integer() else v}" for f, v in m.items())
               for k, m in state["mappings"].items() if m != SOURCES[k]["mapping"]]
    lines += changed or ["- None."]
    lines += ["", "## What the users said", ""]
    lines += [f"- Minute {n['minute']}, {n['who']}: {n['text']}" for n in state["notes"]] or ["- No notes yet."]
    return "\n".join(lines) + "\n"
