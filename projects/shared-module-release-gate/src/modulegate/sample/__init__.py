"""The invented module and workspaces the app opens with."""

import json
from pathlib import Path

HERE = Path(__file__).parent


def _files(folder: str) -> dict[str, str]:
    return {p.name: p.read_text() for p in sorted((HERE / folder).glob("*.tf"))}


def load() -> dict:
    folder = HERE / "workspaces"
    return {
        "module": "postgres",
        "current_version": "3.2.0",
        "version": "3.3.0",
        "current": _files("current"),
        "candidate": _files("candidate"),
        "workspaces": [
            {**w, "main": (folder / f"{w['name']}.tf").read_text(),
             "state": (folder / f"{w['name']}.tfstate.json").read_text()}
            for w in json.loads((folder / "index.json").read_text())],
    }
