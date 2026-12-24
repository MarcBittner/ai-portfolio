"""The reader's own map and answers: the release command, the upload form, and input that cannot be read."""
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from answer_replay.answers import BadAnswer, parse, split, write
from answer_replay.api import create_app
from answer_replay.cli import main
from answer_replay.judge import judge
from answer_replay.library import DATA, BadMap, read_map, sample_answers

OLD, NEW = (DATA / "maps" / f"{b}.json" for b in ("8.3.0", "8.4.0"))
ANSWERS = DATA / "answers"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    return TestClient(create_app(tmp_path_factory.mktemp("own")))


def test_the_command_fails_a_release_with_a_wrong_answer(tmp_path, capsys):
    report = tmp_path / "report.json"
    args = ["check", "--map", str(NEW), "--answers", str(ANSWERS), "--report", str(report)]
    assert main([*args, "--fail-on", "wrong-result"]) == 1
    assert json.loads(report.read_text())["failed"] == ["A-09", "A-15"]
    assert main([*args, "--fail-on", "not-checked"]) == 0
    assert main([*args, "--limit", "3", "--fail-on", "not-checked"]) == 1


def test_the_command_passes_a_clean_library(capsys):
    assert main(["check", "--map", str(OLD), "--answers", str(ANSWERS)]) == 0
    assert json.loads(capsys.readouterr().out)["summary"]["need_attention"] == 0


def test_input_that_was_not_read_is_never_a_pass(tmp_path, capsys):
    (tmp_path / "a.md").write_text("# just a page")
    assert main(["check", "--map", str(OLD), "--answers", str(tmp_path)]) == 2
    assert main(["check", "--map", str(tmp_path / "none.json"), "--answers", str(ANSWERS)]) == 2
    with pytest.raises(SystemExit):
        main(["check", "--map", str(OLD), "--answers", str(ANSWERS), "--fail-on", "wrong"])


def test_the_upload_gives_the_same_report_and_stores_nothing(client):
    before = client.get("/api/overview").json()
    r = client.post("/api/check", files={"new_map": NEW.open("rb"), "old_map": OLD.open("rb")},
                    data={"pasted": "\n".join(p.read_text() for p in sorted(ANSWERS.glob("*.md")))}).json()
    assert r["summary"] == {"answers": 24, "wrong": 2, "wrong_passed_by_words": 2, "need_attention": 10,
                            "need_attention_passed_by_words": 7}
    phone = next(a for a in r["answers"] if a["id"] == "A-15")
    assert phone["before"] == "works" and "**Suspend service**" in phone["repair"]["markdown"]
    assert client.get("/api/overview").json() == before


def test_the_upload_says_what_is_wrong_with_a_file(client):
    broken = json.loads(NEW.read_text())
    broken["screens"]["home"]["controls"][0]["leads_to"] = "nowhere"
    r = client.post("/api/check", files={"new_map": ("m.json", json.dumps(broken))}, data={"pasted": "x"})
    assert r.status_code == 422 and "'My line': leads to 'nowhere'" in r.json()["detail"]
    good = ("answers", ("a.md", (ANSWERS / "A-01.md").read_bytes()))
    r = client.post("/api/check", files=[("new_map", NEW.open("rb")), good, ("answers", ("b.md", b"no header"))])
    assert r.json()["could_not_read"] == ["b.md: the header between two lines of dashes is missing"]
    r = client.post("/api/check", files={"new_map": ("m.json", b" " * 6_000_000)})
    assert r.status_code == 413


def test_one_android_screen_says_labels_only(client):
    body = {"xml": (Path(__file__).parent / "dumps/my_line.xml").read_text(), "answer": (ANSWERS / "A-15.md").read_text()}
    r = client.post("/api/screen-check", json=body).json()
    assert r["scope"] == "labels only: the result was not checked"
    assert client.post("/api/screen-check", json={**body, "xml": "nothing"}).status_code == 422


def test_answers_survive_a_round_trip_and_bad_ones_say_why():
    for a in sample_answers():
        assert parse(write(a)) == a
    assert len(split("\n".join(write(a) for a in sample_answers()))) == 24
    good = write(sample_answers()[0])
    two = parse(good.replace("1. Open **Usage**.", "1. Open **Usage** and tap **Home**."))
    assert two.controls() == ["Usage", "Home"]
    for wrong, why in ((good.replace("goal: screen usage", "goal: usage"), "neither"), (good.replace("**", ""), "bold"),
                       (good.replace("goal:", "aim:"), "aim")):
        with pytest.raises(BadAnswer, match=why):
            parse(wrong)
    with pytest.raises(BadMap):
        read_map("{")


def test_the_examples_in_the_format_page_work():
    blocks = re.findall(r"```(?:json)?\n(.*?)```", (DATA / "format.md").read_text(), re.DOTALL)
    m, a = read_map(blocks[0]), parse(blocks[1])
    assert {r.facts["plan"]: r.verdict for r in judge(a, m).runs} == {"prepaid": "not-possible", "monthly": "works"}


def test_every_count_in_the_documents_is_the_measured_one(client):
    root = Path(__file__).parents[1]
    readme, questions = (root / "README.md").read_text(), (root / "docs/QUESTIONS.md").read_text()
    s = client.post("/api/builds/8.4.0/replay").json()["summary"]
    e = client.post("/api/evaluation").json()["test"]
    line = f"{e['wrong']} wrong, {e['declined']} declined, {e['asked first']} asked first, {e['right']} right"
    assert line in readme and line in questions
    assert f"passes {s['need_attention_passed_by_words']} of the {s['need_attention']}" in readme
    b = json.loads((root / "docs/benchmark.json").read_text())
    for part in b.values():
        assert re.search(rf"{part['answers']:,} answers[^\n]*: {part['elapsed_ms']:,} ms", questions)
