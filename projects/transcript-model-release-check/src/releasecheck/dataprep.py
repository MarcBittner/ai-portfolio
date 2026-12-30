"""Screens reviewed transcript rows before they become training data."""

import hashlib
import json
import re

from .scoring import words

MAX_SECONDS = 30.0  # Whisper reads audio in 30 second windows
ALIEN_NUMBER = re.compile(r"\bA[- ]?\d{3}[- ]?\d{3}[- ]?\d{2,3}\b")
PHONE = re.compile(r"\b\d{3}[-. ]\d{3}[-. ]\d{4}\b")


def _key(text: str) -> str:
    return " ".join(words(text))


def split_of(hearing: str) -> str:
    """By hearing, not by row, so one voice and one case never sit on both sides."""
    return "validation" if hashlib.sha256(hearing.encode()).digest()[0] < 52 else "train"


def screen(rows: list[dict], test_texts: list[str]) -> dict:
    tests = {_key(t) for t in test_texts}
    seen, out, jsonl = set(), [], []
    for row in rows:
        text, seconds = row["text"].strip(), row["seconds"]
        key = _key(text)
        drop = None
        if not key:
            drop = "no text"
        elif "[inaudible]" in text.lower():
            drop = "marked inaudible"
        elif seconds > MAX_SECONDS:
            drop = "longer than the 30 second window"
        elif seconds <= 0 or not 0.5 <= len(key.split()) / seconds <= 5:
            drop = "words and audio length do not fit"
        elif key in tests:
            drop = "same words as a test segment"
        elif (row["hearing"], key) in seen:
            drop = "duplicate"
        seen.add((row["hearing"], key))
        clean, ids = ALIEN_NUMBER.subn("[ID]", text)
        clean, phones = PHONE.subn("[PHONE]", clean)
        split = None if drop else split_of(row["hearing"])
        out.append({**row, "text": clean, "dropped": drop, "redacted": ids + phones, "split": split})
        if split:
            record = {"audio": row["audio"], "text": clean, "seconds": seconds, "split": split}
            jsonl.append(json.dumps(record))
    return {
        "rows": out,
        "kept": len(jsonl),
        "dropped": len(rows) - len(jsonl),
        "redacted": sum(r["redacted"] for r in out if not r["dropped"]),
        "train": sum(r["split"] == "train" for r in out),
        "validation": sum(r["split"] == "validation" for r in out),
        "jsonl": "\n".join(jsonl),
    }
