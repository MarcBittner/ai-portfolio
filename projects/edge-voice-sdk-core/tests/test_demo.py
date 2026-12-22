import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from evsdkdemo import binding, offline, release
from evsdkdemo.api import app

client = TestClient(app)


def stream(clip, **extra):
    return client.post("/api/stream", json={"clip": clip, **extra}).json()


def test_streaming_events_do_not_depend_on_chunk_size():
    small, large = stream("two-commands", chunk_ms=7), stream("two-commands", chunk_ms=1000)
    assert small["events"] == large["events"]
    edges = [e["type"] for e in small["events"] if e["type"] != "partial"]
    assert edges == ["speech_start", "speech_end"] * 2
    assert small["feed_before_start"] == "E_BAD_STATE"
    assert small["health"]["utterances"] == 2 and small["health"]["rejected_calls"] == 1


@pytest.mark.parametrize("clip,hangover,utterances", [
    ("silence", 300, 0), ("short-pause", 300, 1), ("short-pause", 100, 2), ("plant-noise", 300, 1)])
def test_endpointing(clip, hangover, utterances):
    assert stream(clip, hangover_ms=hangover)["health"]["utterances"] == utterances


def test_old_client_passes_current_build_and_fails_broken_one():
    assert release.check("current")["release"] == "ALLOWED"
    broken = release.check("broken")
    assert broken["release"] == "BLOCKED" and not broken["client_ok"]


def test_removed_symbol_blocks(tmp_path, monkeypatch):
    (tmp_path / "symbols.txt").write_text("evsdk_create evsdk_reset")
    monkeypatch.setattr(release, "BASELINE", tmp_path)
    result = release.check("current")
    assert result["removed"] == ["evsdk_reset"] and result["release"] == "BLOCKED"


@pytest.mark.parametrize("case,status", [
    ("valid", "OK"), ("edited", "E_SIGNATURE"), ("copied", "E_WRONG_DEVICE"),
    ("expired", "E_EXPIRED"), ("rollback", "E_CLOCK_ROLLBACK")])
def test_license(case, status):
    assert offline.check_license(case)["status"] == status


@pytest.mark.parametrize("case,status,installed", [
    ("valid", "OK", 13), ("altered", "E_DIGEST", 12), ("stranger", "E_SIGNATURE", 12),
    ("older", "E_OLDER_PACK", 12)])
def test_pack(case, status, installed):
    assert offline.check_pack(case) == {"status": status, "installed_after": installed}


def test_backend_falls_back_to_what_both_support():
    assert binding.select_backend(["NPU", "CPU"], ["GPU", "CPU"]) == "CPU"
    assert client.get("/api/backend?device=GPU,CPU&model=NPU,GPU,CPU").json() == {"backend": "GPU"}


def test_packages_rebuild_identically(tmp_path):
    root = Path(__file__).parents[1]
    subprocess.run([sys.executable, str(root / "tools" / "package.py"), str(tmp_path)], check=True)
    assert '"rebuild_identical": true' in (tmp_path / "manifest.json").read_text()
