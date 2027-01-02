"""Recorded replies of two Claude models, found by the hash of the exact prompt. No live model call."""

import hashlib
import json
import math
from functools import cache
from pathlib import Path

DATA = Path(__file__).parent / "data"


class NoRecording(Exception):
    pass


def digest(prompt):
    return hashlib.sha256(prompt.encode()).hexdigest()


@cache
def recordings():
    return json.loads((DATA / "recorded.json").read_text())


def recorded(size, prompt):
    reply = recordings()[size]["replies"].get(digest(prompt))
    if reply is None:
        raise NoRecording(f"no recorded reply of the {size} model fits this prompt")
    return reply


async def recorded_reader(size, prompt):
    return recorded(size, prompt)


def tokens(text):
    return math.ceil(len(text) / 4)


def cost(size, prompt, reply):
    price = json.loads((DATA / "prices.json").read_text())[size]
    return (tokens(prompt) * price["in"] + tokens(reply) * price["out"]) / 1_000_000
