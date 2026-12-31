"""The question as a model sees it: the saved instructions, then each chosen picture, then the question."""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / "data" / "plan.json").read_text())
ELEMENTS = json.loads((ROOT / "data" / "elements.json").read_text())
SOURCES = {s["id"]: s for s in PLAN["sources"]}
SYSTEM = (ROOT / "data" / "prompt.txt").read_text()


def parts(question: str, evidence: list[str]) -> list[tuple[str, str]]:
    """("text", words) and ("image", base64 PNG) in the order they are sent."""
    out = []
    for source in evidence:
        size = ELEMENTS[source]
        out.append(("text", f"Source id: {source} ({SOURCES[source]['title']}), "
                            f"{size['width']} x {size['height']} pixels"))
        out.append(("image", base64.b64encode((ROOT / "evidence" / f"{source}.png").read_bytes()).decode()))
    out.append(("text", f"Question: {question}"))
    return out


def key(question: str, evidence: list[str]) -> str:
    """The name of one recorded answer: the question and the set of evidence, in the page's order."""
    return question + "|" + ",".join(s for s in SOURCES if s in evidence)


def parse(reply: str) -> dict:
    """The JSON object in a model reply, fenced or not. Raises ValueError when there is none."""
    start, end = reply.find("{"), reply.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in the reply")
    return json.loads(reply[start:end + 1])
