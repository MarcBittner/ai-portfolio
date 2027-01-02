"""The page's counts against a count made straight from the files, and the record."""

import csv
import io
import json
import threading
from pathlib import Path
from urllib.request import urlopen

import pytest

from labelcheck import decide, server

DATA = Path(__file__).resolve().parents[1] / "src" / "labelcheck" / "data"


@pytest.fixture(scope="module")
def base():
    web = server.make_server(0, "127.0.0.1")
    threading.Thread(target=web.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{web.server_address[1]}"
    web.shutdown()


def get(base, path):
    with urlopen(base + path, timeout=10) as response:
        return response.read()


@pytest.mark.parametrize("setting", decide.SETTINGS)
def test_counts_on_the_page_equal_a_count_from_the_files(base, setting):
    record = json.loads((DATA / "record.json").read_text())
    limits = json.loads((DATA / "limits.json").read_text())
    passed = person = bad_passed = good_stopped = 0
    for roll in range(1, 7):
        answers = json.loads((DATA / "answers" / f"R{roll}.json").read_text())
        for m in json.loads((DATA / "measurements" / f"roll-{roll}.json").read_text()):
            ok = decide.decide(m, record, limits, setting)["decision"] == "pass"
            passed += ok
            person += not ok
            bad_passed += ok and answers[m["id"]]["bad"]
            good_stopped += not ok and not answers[m["id"]]["bad"]
    shown = json.loads(get(base, f"/api/check?setting={setting}"))
    assert (shown["passed"], shown["person"], shown["bad_passed"], shown["good_stopped"]) == (
        passed, person, bad_passed, good_stopped)
    assert (shown["total"], shown["bad"], shown["good"]) == (240, 60, 180)
    assert len(shown["held"]) == person and len(shown["missed"]) == bad_passed


def test_sixty_bad_labels_ten_of_each_kind(base):
    kinds = json.loads(get(base, "/api/check"))["kinds"]
    assert sorted(k["of"] for k in kinds if k["bad"]) == [10] * 6


def test_the_record_is_the_same_file_every_time(base):
    first = get(base, "/record.csv?setting=middle")
    assert first == get(base, "/record.csv?setting=middle")
    rows = list(csv.reader(io.StringIO(first.decode())))
    assert "release is a person's decision" in rows[0][0]
    assert len(rows) == 242 and rows[1][-1] == "limits version"


def test_every_held_label_has_a_photo_and_a_reason(base):
    for item in json.loads(get(base, "/api/check?setting=strict"))["held"]:
        assert item["reason"].endswith(".") and "None" not in item["reason"]
        assert get(base, f"/photos/{item['id']}.jpg")[:2] == b"\xff\xd8"


@pytest.mark.parametrize("path,status", [
    ("/api/check?setting=lenient", 422), ("/photos/../record.json", 404), ("/photos/R9-01.jpg", 404),
    ("/data/answers/R1.json", 404), ("/%2e%2e/limits.json", 404),
])
def test_only_what_is_listed_is_served(path, status):
    assert server.answer(path)[0] == status
