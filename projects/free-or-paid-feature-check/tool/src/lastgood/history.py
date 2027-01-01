"""A list of every check, kept beside the saved profile."""

import datetime
import json
from pathlib import Path


def path_for(profile_path):
    return Path(profile_path).with_name("lastgood-history.jsonl")


def add(profile_path, file, found):
    entry = {
        "when": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "file": file,
        "changes": [f["text"] for f in found],
    }
    with open(path_for(profile_path), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")


def read(profile_path):
    try:
        with open(path_for(profile_path), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        return []
