"""The prompt for one set of papers, and the recorded answers to it. No model is called while the app runs."""

import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
SCHEMA = json.loads((DATA / "schema.json").read_text())
ENVELOPE = {"email": "an email", "requests": "a request served by the other side", "order": "a document headed as a court order",
            "attachment": "a file attached to an email"}


def prompt(case: str, papers: list[dict]) -> str:
    shown = "\n\n".join(
        f'=== paper id "{p["id"]}" ({ENVELOPE[p["type"]]}) ===\n{p["text"]}' for p in papers)
    return (DATA / "prompt.md").read_text().replace("{case}", case).replace(
        "{schema}", json.dumps(SCHEMA)).replace("{papers}", shown)


def recorded(name: str) -> list[str]:
    """The answers recorded for one set of papers, first try first."""
    return json.loads((DATA / "readings" / f"{name}.json").read_text())["answers"]
