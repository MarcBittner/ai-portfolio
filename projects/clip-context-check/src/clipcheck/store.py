"""The recorded answers of the model, with every link checked against the talk before use."""

import json
from pathlib import Path

from .decide import verify_links
from .talks import TALKS

ANSWERS = Path(__file__).parent / "answers"


def answer(name: str) -> dict:
    """The JSON object in a recorded answer; a model may wrap it in a code fence."""
    path = ANSWERS / f"{name}.txt"
    if not path.exists():
        return {}
    text = path.read_text()
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


LINKS, REFUSED = {}, {}
for _id, _talk in TALKS.items():
    LINKS[_id], REFUSED[_id] = verify_links(_talk, answer(f"links_{_id}").get("links", []))
