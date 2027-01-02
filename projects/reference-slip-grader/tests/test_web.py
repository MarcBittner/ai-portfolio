import io
import json
import subprocess
import sys
import threading
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer

import pytest

from refslip import grade, prompts, web


def get(path):
    status, _, body = web.respond(path)
    return status, json.loads(body)


def verdicts(plate):
    return [a["verdict"] for a in get(f"/api/grade?plate={plate}")[1]["answers"]]


def test_the_recorded_answers_on_their_own_plates():
    assert verdicts("slips") == ["fail", "pass"]
    assert verdicts("holds") == ["pass", "pass"]


def test_the_earlier_answer_is_graded_again_on_the_plate_that_holds():
    moved = get("/api/grade?plate=holds")[1]["moved"]
    assert moved["old"]["verdict"] == "fail"
    assert [r["n"] for r in moved["old"]["rules"] if not r["ok"]] == [3, 5]
    assert moved["line"] == "Before: three cups open, one answer passed. Now: none open, both pass."
    assert "nothing needs" in moved["earlier"]
    assert get("/api/grade?plate=slips")[1]["moved"] is None


def test_the_page_grades_the_plate_the_model_was_given():
    for plate in web.PLATES:
        assert web.csv_of(plate) == prompts.plate_csv(plate)
        for key, _, _ in web.ANSWERS:
            assert (web.DATA / "prompts" / f"{key}-{plate}.txt").read_text().endswith(web.csv_of(plate))


def test_the_picture_data_does_not_give_the_explanation_away():
    cups = get("/api/plate?plate=slips")[1]["cups"]
    assert len(cups) == 96 and set(cups[0]) == {"position", "kind", "strength"}
    assert all(c["strength"] < 50 for c in cups if c["position"] in (87, 91, 94))


def test_unknown_plate_and_path():
    assert get("/api/grade?plate=other")[0] == 422
    assert get("/api/nothing")[0] == 404


def test_the_download_grades_on_its_own(tmp_path):
    zipfile.ZipFile(io.BytesIO(web.task_zip())).extractall(tmp_path)

    def run(answer):
        (tmp_path / "answer.json").write_text(answer)
        command = [sys.executable, "-E", "-m", "refslip.grade", "plate.csv", "answer.json"]
        return subprocess.run(command, check=False, cwd=tmp_path, capture_output=True, text=True, timeout=60)

    good = run(web.answer_text("b", "slips"))
    assert good.returncode == 0 and "PASSES" in good.stdout and good.stdout.count("rule ") == 5
    assert run(web.answer_text("a", "slips")).returncode == 1
    assert run("{").returncode == 2


def test_command_without_files_exits_2(capsys):
    assert grade.main(["no.csv", "no.json"]) == 2
    assert grade.main([]) == 2


@pytest.fixture
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), web.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_server_answers_health_and_refuses_writes(server):
    with urllib.request.urlopen(f"{server}/health", timeout=5) as response:
        assert response.status == 200
    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(urllib.request.Request(f"{server}/api/grade", data=b"x"), timeout=5)
    assert refused.value.code == 405
