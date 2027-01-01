"""The made-up conversations and the model's recorded replies to them."""
import json
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent


@lru_cache
def conversations() -> dict:
    return json.loads((HERE / "conversations.json").read_text())


@lru_cache
def recorded() -> dict:
    return json.loads((HERE / "recorded_answers.json").read_text())


@lru_cache
def scenarios() -> dict:
    return json.loads((HERE / "scenarios.json").read_text())
