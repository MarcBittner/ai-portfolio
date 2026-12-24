"""What a visitor may send. Nothing here needs the lab."""

import base64
import io
import stat
import time
import zipfile
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sharedfate.api import app
from sharedfate.sample.source import example, sample_files

client = TestClient(app)
GOOD = """import requests
from fastapi import FastAPI
app = FastAPI()
@app.get('/a')
async def a():
    requests.get('http://x.example', timeout=1)
"""


def zipped(files) -> str:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in files.items() if isinstance(files, dict) else files:
            archive.writestr(name, text)
    return base64.b64encode(out.getvalue()).decode()


def send(**body):
    started = time.monotonic()
    answer = client.post("/api/scan", json=body)
    assert time.monotonic() - started < 10
    return answer


def test_pasted_code_and_a_zip_give_the_same_findings():
    pasted = send(files=[{"name": "main.py", "text": example()}]).json()
    packed = send(zip=zipped({"main.py": example()})).json()
    assert pasted["scan"]["findings"] == packed["scan"]["findings"]
    assert {f["rule"] for f in pasted["scan"]["findings"]} == {"blocks-loop", "holds-connection", "thread-wait"}


def test_a_real_service_gets_map_plan_and_terraform():
    answer = send(zip=zipped(sample_files()), traffic="/claims/1/submit,9\n").json()
    assert answer["plan"]["groupings"] == 203 and "aws_lb_listener_rule" in answer["terraform"]
    assert answer["traffic"]["assumed"] is False


def test_paths_that_leave_the_folder_are_refused_and_the_rest_is_read(tmp_path):
    link = zipfile.ZipInfo("link.py")
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    answer = send(zip=zipped([("../../evil.py", GOOD), ("/etc/evil.py", GOOD), ("C:\\evil.py", GOOD),
                              (link, "/etc/passwd"), ("app/main.py", GOOD)])).json()
    assert len(answer["refused"]) == 4 and len(answer["scan"]["routes"]) == 1


def test_a_bomb_of_one_gigabyte_is_refused():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive, archive.open("bomb.py", "w") as entry:
        block = b"\0" * 2**20
        for _ in range(1024):
            entry.write(block)
    answer = send(zip=base64.b64encode(out.getvalue()).decode())
    assert answer.status_code == 422 and "larger than" in answer.json()["detail"]


def test_ten_thousand_files_are_refused():
    answer = send(zip=zipped({f"m{n}.py": "x = 1\n" for n in range(10_000)}))
    assert answer.status_code == 422 and "10000 files" in answer.json()["detail"]


@pytest.mark.parametrize("bad", [
    "def broken(:\n", "x = " + "[" * 10_000 + "]" * 10_000, "x = " + "a." * 60_000 + "b", "x = " + "-" * 100_000 + "1",
    "x = 1\0", "y = " + "+".join("1" * 60_000)])
def test_a_file_that_cannot_be_read_is_listed_or_stops_the_reading(bad):
    answer = send(zip=zipped({"main.py": GOOD, "bad.py": bad}))
    if answer.status_code == 200:
        body = answer.json()
        assert len(body["scan"]["findings"]) == 1
        assert [u["file"] for u in body["scan"]["unreadable"]] in (["bad.py"], [])
    else:
        assert answer.status_code == 422 and answer.json()["detail"]


def test_code_that_doubles_at_every_call_ends():
    chain = "".join(f"def f{n}(x):\n    f{n + 1}(lambda: x)\n    f{n + 1}(lambda: x)\n" for n in range(30))
    text = GOOD + chain + "def f30(x):\n    pass\n@app.get('/b')\ndef b():\n    f0(1)\n"
    answer = send(files=[{"name": "main.py", "text": text}])
    assert answer.status_code == 200 and "too many calls" in str(answer.json()["scan"]["unfollowed"])


def test_nothing_that_was_sent_is_run_or_kept():
    mark = Path("/tmp/shared-fate-was-here")
    mark.unlink(missing_ok=True)
    text = f"open({str(mark)!r}, 'w').write('x')\n" + GOOD
    assert send(files=[{"name": "main.py", "text": text}]).status_code == 200
    assert not mark.exists()


def test_junk_gets_a_reason():
    for body in ({"zip": "bm90IGEgemlw"}, {"zip": "???"}, {}, {"files": [{"name": "a.py", "text": "x = 1"}]},
                 {"processes": 0}):
        answer = send(**body)
        assert answer.status_code == 422 and answer.json()["detail"]
    assert client.post("/api/scan", content=b"x" * 8_000_001).status_code == 413


@pytest.mark.parametrize("body, words", [
    ({"processes": 0}, "Processes must be a whole number from 1 to 40"),
    ({"pool": 1.5}, "Connections per process must be a whole number from 1 to 100"),
    ({"db_limit": 0}, "Connection limit of the database must be a whole number from 1 to 10000"),
    ({"traffic": "x" * 200_001}, "CSV")])
def test_a_wrong_field_is_named(body, words):
    answer = send(files=[{"name": "main.py", "text": GOOD}], **body)
    assert answer.status_code == 422 and words in answer.json()["detail"]


def test_a_mistyped_address_leads_to_the_page(tmp_path):
    from sharedfate.api import with_page

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("the page")
    pages = TestClient(with_page(FastAPI(), tmp_path))
    assert pages.get("/nowhere").text == "the page"
    assert pages.get("/api/nowhere").status_code == 404


def test_text_that_is_not_python_is_not_called_clean():
    answer = send(files=[{"name": "main.py", "text": "hello world"}])
    assert answer.status_code == 422
    assert "main.py:1" in answer.json()["detail"] and "could not be read" in answer.json()["detail"]
