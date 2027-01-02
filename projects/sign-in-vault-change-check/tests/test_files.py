"""The committed plans must be the ones made from the committed .tf and .bicep files."""

import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_plans_match_their_sources():
    spec = importlib.util.spec_from_file_location("hash_sources", ROOT / "scripts" / "hash_sources.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.current() == json.loads((ROOT / "changes" / "hashes.json").read_text())
