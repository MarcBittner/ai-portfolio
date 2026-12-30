import json

from fastapi.testclient import TestClient

from speech_intake.api import app
from speech_intake.audio import measure, read_wav, write_wav
from speech_intake.cli import main
from speech_intake.data import SOURCES, sample, synth
from speech_intake.pipeline import Rules, screen

client = TestClient(app)


def test_every_planted_fault_is_found_and_no_good_clip_is_dropped():
    reason = {"unlicensed": "license", "dup": "duplicate", "phone": "rate", "upsampled": "upsampled",
              "clipped": "clipped", "noise": "noise", "silence": "silence"}
    for key in SOURCES:
        clips = sample(key)
        for clip, row in zip(clips, screen(list(clips), Rules()), strict=True):
            if clip["kind"] == "ok":
                assert row["keep"], (row["id"], row["why"], row)
            else:
                assert reason[clip["kind"]] in row["why"], (row["id"], clip["kind"], row)


def test_run_prices_a_usable_hour_and_rules_change_it():
    strict = client.get("/api/run/podcasts").json()
    loose = client.get("/api/run/podcasts?require_license=false").json()
    assert 0 < strict["kept"] < loose["kept"] < strict["clips"]
    assert strict["usd_per_usable_hour"] > loose["usd_per_usable_hour"]
    lines = client.get("/api/manifest/podcasts").text.splitlines()
    assert len(lines) == strict["kept"] and all(json.loads(x)["keep"] for x in lines)


def test_uploaded_clip_is_judged_and_bad_input_names_the_field():
    good = write_wav(*synth("mine", "ok"))
    assert client.post("/api/check", content=good).json()["keep"] is True
    loud = write_wav(*synth("mine", "clipped"))
    assert "clipped" in client.post("/api/check", content=loud).json()["why"]
    r = client.post("/api/check", content=b"not audio")
    assert r.status_code == 422 and r.json()["detail"].startswith("file:")
    assert client.get("/api/run/podcasts?min_snr_db=x").status_code == 422
    assert client.get("/api/run/nowhere").status_code == 404
    assert client.post("/api/check", content=b"0" * 6_000_001).status_code == 413


def test_clip_served_is_the_clip_measured():
    got = measure(*read_wav(client.get("/api/clip/readings/11").content))
    assert got == sample("readings")[10]["metrics"]


def test_command_line_screens_files_and_reports_the_unreadable(tmp_path, capsys):
    a, b, c = tmp_path / "a.wav", tmp_path / "b.wav", tmp_path / "c.wav"
    audio, rate = synth("cli", "ok")
    a.write_bytes(write_wav(audio, rate))
    b.write_bytes(write_wav([v // 2 for v in audio], rate))
    c.write_bytes(b"junk")
    assert main([str(a), str(b), str(c)]) == 1
    rows = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert [r["keep"] for r in rows] == [True, False] and rows[1]["why"] == ["duplicate"]
