"""The page shows saved results, so they must still belong to the plugin's files and add up."""

import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FILES = [p for p in (ROOT / "data" / "results.json", ROOT / "data" / "results-week2.json") if p.is_file()]


def fingerprint() -> str:
    plugin = ROOT / "plugin" / "lead-matching"
    digest = hashlib.sha256()
    for name in sorted(p.relative_to(plugin).as_posix() for p in plugin.rglob("*") if p.is_file()):
        digest.update(name.encode() + b"\0" + (plugin / name).read_bytes() + b"\0")
    return digest.hexdigest()


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_the_saved_run_belongs_to_these_plugin_files(path):
    assert json.loads(path.read_text())["fingerprint"] == fingerprint(), "the plugin changed: run run/wordpress.sh again"


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_the_figures_add_up_and_no_request_is_lost(path):
    run = json.loads(path.read_text())
    assert run["requests"] == 240
    for rule, r in run["rules"].items():
        assert r["one"] + r["none"] + r["two"] <= r["people"], rule
        assert (len(r["none_list"]), len(r["two_list"]), len(r["colleague_list"])) == (r["none"], r["two"], r["colleague"])
        delivery = r["delivery"]
        assert delivery["stored"] == delivery["in_list"] == run["requests"] < delivery["presses"]
        assert min(delivery["answers_lost"], delivery["busy"], delivery["over_limit"]) > 0


def test_the_made_up_numbers_are_in_the_reserved_range():
    for name in ("week1.json", "cases.json"):
        data = json.loads((ROOT / "data" / name).read_text())
        requests = data.get("requests") or [r for case in data["cases"] for r in case["requests"]]
        for r in requests:
            digits = "".join(c for c in r["phone"] if c.isdigit())[-7:]
            assert digits.startswith("55501"), r["phone"]
