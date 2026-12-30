from fastapi.testclient import TestClient

from cutcheck import core
from cutcheck.api import app
from cutcheck.data import PLATFORMS, SHOTS

client = TestClient(app)
# What an editor decides by hand: the take, and one shorter line.
CHOICES = {"SH020": {"take": "B"}, "SH070": {"take": "B"}, "SH080": {"take": "B"},
           "SH040": {"caption": "Someone wanted me to find it."}}


def fails(shot_id, platform="youtube", **edit):
    shot = next(s for s in core.review(platform, {shot_id: edit})["shots"] if s["id"] == shot_id)
    return {c["check"] for c in shot["checks"] if not c["ok"]}


def test_missing_wardrobe_holds_the_release_and_no_edit_repairs_it():
    assert fails("SH020") == {"continuity"}
    fixed = core.safe_fixes("youtube", {})
    assert "continuity" in fails("SH020", **fixed.get("SH020", {}))
    assert fails("SH020", take="B") == set()
    assert client.post("/api/export", json={}).status_code == 409


def test_editors_choices_plus_safe_fixes_open_the_gate_on_every_platform():
    for platform in PLATFORMS:
        r = core.review(platform, core.safe_fixes(platform, CHOICES))
        assert r["ready"], (platform, r["blockers"])


def test_safe_fixes_never_choose_a_take_or_rewrite_a_line():
    for edit in core.safe_fixes("tiktok", {}).values():
        assert set(edit) <= {"trim", "gain", "crop"}


def test_new_prompt_version_reports_what_it_breaks():
    c = core.compare("youtube")
    assert "SH060 continuity" in c["broken"] and "SH020 continuity" in c["fixed"]
    assert c["verdict"].startswith("Do not switch")


def test_edit_list_has_one_event_per_shot_and_no_gaps():
    r = client.post("/api/export", json={"edits": core.safe_fixes("youtube", CHOICES)})
    assert r.status_code == 200
    events = [line.split() for line in r.text.splitlines() if line[:3].isdigit()]
    assert len(events) == len(SHOTS)
    assert all(a[-1] == b[-2] for a, b in zip(events, events[1:], strict=False))
    assert events[0][-1] == "00:00:04:00"


def test_pasted_captions_and_wrong_input():
    srt = "1\n00:00:00,000 --> 00:00:01,000\nThis line is far too long to read in one second.\n\n" \
          "2\n00:00:00,500 --> 00:00:02,000\nRun."
    r = client.post("/api/captions", json={"srt": srt}).json()
    assert r["bad"] == 2 and "overlaps" in r["cues"][1]["problems"][0]
    for path, body, field in (("/api/captions", {"srt": "hello"}, "srt"),
                              ("/api/review", {"platform": "vhs"}, "platform"),
                              ("/api/review", {"edits": {"SH010": {"gain": "loud"}}}, "edits.SH010.gain")):
        r = client.post(path, json=body)
        assert r.status_code == 422 and r.json()["field"] == field, r.text
