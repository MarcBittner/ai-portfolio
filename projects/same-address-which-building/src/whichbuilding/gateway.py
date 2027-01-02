"""One job: a pair goes in; route, verdict and cost come out."""

import hashlib
import json
import math
import re
from pathlib import Path

from .proof import proven, tally

HERE = Path(__file__).parent
PROMPT = (HERE / "prompt.txt").read_text()
# Dollars for a million tokens, Anthropic's public price list.
MODELS = {
    "small": {"name": "claude-haiku-5-5", "label": "Claude Haiku 5.5", "input": 0.10, "output": 0.50},
    "large": {"name": "claude-opus-5-6", "label": "Claude Opus 5.6", "input": 4.00, "output": 20.00},
}
LINE = re.compile(r"^\W*(p[0-9a-f]{10})\W+(same|different|cannot_tell)\b", re.MULTILINE)


def proof_key(model: str, prompt: str | None = None) -> str:
    return hashlib.sha256(f"{model}\n{PROMPT if prompt is None else prompt}".encode()).hexdigest()


def tokens(text: str) -> int:
    """An estimate, not a count: one token for each 4 characters."""
    return math.ceil(len(text) / 4)


def replies(stored: dict) -> dict:
    """Pair id to verdict, read from the raw replies. Only ids that were asked in that lot count."""
    got = {}
    for lot in stored.get("lots", []):
        for pair, verdict in LINE.findall(lot["reply"]):
            if pair in lot["pair_ids"]:
                got.setdefault(pair, verdict)
    return got


class Gateway:
    def __init__(self, checked: list, prompt: str | None = None, folder: Path = HERE / "data"):
        self.prompt = PROMPT if prompt is None else prompt
        self.verdicts, self.proof, self.thinking = {}, {}, {}
        for size, model in MODELS.items():
            path = folder / f"verdicts-{size}.json"
            stored = json.loads(path.read_text()) if path.exists() else {}
            # A proof belongs to one model name and one prompt text; anything else has none.
            mine = stored.get("key") == proof_key(model["name"], self.prompt)
            got = replies(stored) if mine else {}
            self.verdicts[size] = got
            lots = stored.get("lots", []) if mine else []
            asked = sum(len(lot["pair_ids"]) for lot in lots)
            self.thinking[size] = round(sum(lot["thinking_tokens"] or 0 for lot in lots) / asked) if asked else 0
            self.proof[size] = {
                kind: tally([(got.get(i), same) for i, _, k, same in checked if k == kind])
                for kind in {k for _, _, k, _ in checked}
            } if got else {}

    def cost_cents(self, size: str, tokens_in: int, tokens_out: int) -> float:
        model = MODELS[size]
        return (tokens_in * model["input"] + tokens_out * model["output"]) / 1_000_000 * 100

    def route(self, pair: str, text: str, kind: str, bar: int) -> tuple:
        """(verdict or None, who settled it, calls). The cheapest proven model first."""
        calls = []
        for size, model in MODELS.items():
            entry = self.proof[size].get(kind)
            if not proven(entry, bar):
                continue
            verdict = self.verdicts[size].get(pair)
            if verdict is None:
                continue
            tokens_in, tokens_out = tokens(self.prompt + f"PAIR {pair}\n{text}"), tokens(f"{pair} {verdict}") + self.thinking[size]
            calls.append({
                "who": size, "model": model["name"], "verdict": verdict, "proof": entry,
                "tokens_in": tokens_in, "tokens_out": tokens_out,
                "cents": self.cost_cents(size, tokens_in, tokens_out),
            })
            if verdict != "cannot_tell":
                return verdict, size, calls
        return None, "nobody", calls
