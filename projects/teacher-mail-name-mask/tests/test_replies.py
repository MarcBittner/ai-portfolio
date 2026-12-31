import json
import re
from pathlib import Path

from mailmask.mask import check
from mailmask.reply import answer, problems
from mailmask.score import unmark

DATA = Path(__file__).resolve().parents[1] / "src" / "mailmask" / "data"
SAMPLES = json.loads((DATA / "samples.json").read_text(encoding="utf-8"))

# Every name written by a person in the four samples, typed out so the test does not trust the detector.
SAMPLE_NAMES = (
    "Maya Okafor Dana Whitfield Maple Hollow Liam Torres Priya Raman Ben Carver Mateo Alvarez Rosa Ellis"
    " cedarbrook Will Grace Miller Joy Bennett"
).split()


def test_no_name_of_the_samples_stands_in_any_saved_prompt():
    prompts = list((DATA / "prompts").glob("*.txt"))
    assert len(prompts) == len(SAMPLES) + 1
    for path in prompts:
        text = path.read_text(encoding="utf-8")
        for name in SAMPLE_NAMES + ["3/14/2017"]:
            assert not re.search(rf"\b{re.escape(name)}\b", text, 0 if name == "Will" else re.I), (path, name)


def test_each_saved_prompt_is_what_the_code_would_send_today():
    instructions = (DATA / "prompts" / "instructions.txt").read_text(encoding="utf-8")
    for sample in SAMPLES:
        got = check(sample["text"], hide=sample["hide"])
        saved = (DATA / "prompts" / f"{sample['id']}.txt").read_text(encoding="utf-8")
        assert saved == instructions + "\n" + got.masked + "\n"


def test_each_sample_gets_its_recorded_reply_with_the_names_back():
    for sample in SAMPLES:
        got = check(sample["text"], hide=sample["hide"])
        reply = answer(got)
        assert reply["source"] == "recorded"
        assert "<" not in reply["text"]
        for value in got.tags.values():
            assert value not in got.masked


def test_a_reply_that_invents_a_tag_is_thrown_away():
    assert problems("Hello <CHILD 2>", {"<CHILD 1>": "Maya"})
    assert problems("Hello <CHILD", {"<CHILD 1>": "Maya"})
    assert problems("", {})
    assert not problems("Hello <CHILD 1>", {"<CHILD 1>": "Maya"})


def test_a_thrown_away_reply_is_answered_by_the_plain_rule(monkeypatch):
    got = check(SAMPLES[0]["text"])
    monkeypatch.setattr("mailmask.reply.recorded", lambda: {got.masked: "Dear <CHILD 9>"})
    reply = answer(got)
    assert reply["source"] == "rule"
    assert "<CHILD 9>" not in reply["text"]


def test_changing_only_a_name_keeps_the_reply_and_puts_the_new_name_back():
    text = SAMPLES[0]["text"].replace("Maya", "Priya")
    reply = answer(check(text))
    assert "Priya Okafor" in reply["text"]
    assert "Maya" not in reply["text"]


def test_a_held_mail_and_a_typed_mail_get_no_reply():
    assert answer(check(SAMPLES[3]["text"])) is None
    assert answer(check("Hello, can you help Maya Okafor open a book?")) is None


def test_unmark_reports_where_each_name_is():
    text, names = unmark("Hi [[Maya]] and [[Bo]].")
    assert [text[a:b] for a, b in names] == ["Maya", "Bo"]
