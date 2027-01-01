"""Written rules that read a team's words. No model is involved."""
import re
from dataclasses import dataclass

PATTERNS = {
    "drive_search": r"search[\w ]{0,30}shared drive",
    "web_search": r"search the web|web search",
    "event_task": r"when a mail arrives",
    "scheduled_task": r"every (monday|week|day|morning)|on a timetable",
    "file_upload": r"\battach\b",
    "data_analysis": r"work out figures",
    "image_gen": r"\bpictures\b",
    "mail_read": r"read (our |the )?(team )?mailbox",
    "agent": r"click through",
}
UNCLEAR = r"everything [\w ]+? has|the same as [\w ]+|full access|whatever [\w ]+? uses?"


@dataclass
class Reading:
    settings: list[str]
    unclear: list[str]


def read_request(text: str) -> Reading:
    flat = " ".join(text.split())
    found = []
    for cap, pattern in PATTERNS.items():
        hit = re.search(pattern, flat, re.IGNORECASE)
        if hit:
            found.append((hit.start(), cap))
    return Reading([cap for _, cap in sorted(found)], [m.group(0) for m in re.finditer(UNCLEAR, flat, re.IGNORECASE)])
