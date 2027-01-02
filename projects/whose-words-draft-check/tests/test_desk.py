import io

import pytest
import webvtt

from ninedrafts import desk, vtt


def ready(table):
    return {d["id"] for d in table["drafts"] if d["state"] == "ready"}


def test_first_check_six_ready_two_stopped_one_for_the_editor():
    table = desk.Desk().check("A")
    states = sorted(d["state"] for d in table["drafts"])
    assert states == ["needs"] + ["ready"] * 6 + ["stopped"] * 2


def test_unapproved_download_is_refused():
    one = desk.Desk()
    one.check("A")
    with pytest.raises(desk.Refused):
        one.download("post2", "txt")


def test_line_changed_in_the_table_revokes_without_a_new_check():
    one = desk.Desk()
    one.check("A")
    one.approve()
    assert one.download("post2", "txt")
    one.db.execute("update line set text = text || ' Maybe.' where text like 'This year the town%'")
    with pytest.raises(desk.Refused):
        one.download("post2", "txt")


def test_choice_b_takes_back_exactly_the_listed_drafts_and_keeps_the_rest():
    one = desk.Desk()
    one.check("A")
    one.approve()
    before = {i: one.download(i, "txt") for i in ready(one.state())}
    table = one.check("B")
    assert set(table["change"]["drafts"]) == {"clip1", "title", "post2"}
    assert len(ready(table)) == 3
    for ident in ready(table):
        assert one.download(ident, "txt") == before[ident]
    post2 = next(d for d in table["drafts"] if d["id"] == "post2")
    assert post2["state"] == "needs" and post2["still_true"]
    assert "title-1" in table["change"]["sentences"]
    one.still_true("post2")
    assert one.download("post2", "txt") == before["post2"]


def test_exported_captions_read_the_same_by_a_second_reader():
    one = desk.Desk()
    one.check("A")
    one.approve()
    text = one.download("clip1", "vtt")
    ours = vtt.parse(text)
    theirs = webvtt.from_buffer(io.StringIO(text)).captions
    assert [(s.start, s.text) for s in ours] == [(c.start_in_seconds_precise, c.text) for c in theirs] or [
        (round(s.start), s.text) for s in ours] == [(c.start_in_seconds, c.text) for c in theirs]
    assert one.download("clip1", "vtt") == text
