import json
import shutil
import threading
import urllib.error
import urllib.request

import pytest
from test_checks import SEEDS, node_test

from edidesk import generate, server
from edidesk.cover import cover


@pytest.fixture
def address():
    httpd = server.make_server(0, "127.0.0.1")
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def get(url):
    with urllib.request.urlopen(url, timeout=10) as response:
        return response.status, response.read()


def personal_values(text):
    element, terminator = text[3], text[105]
    values = set()
    for segment in text.split(terminator):
        parts = segment.strip("\r\n").split(element)
        if parts[0] == "NM1" and len(parts) > 9 and parts[1] in ("IL", "QC"):
            values |= {parts[3], parts[4], parts[9]}
        if parts[0] == "DMG" and len(parts) > 2:
            values.add(parts[2])
    return {v for v in values if len(v) > 2}


def original_values():
    values = set()
    for path in (server.ROOT / "data" / "files").glob("*.edi"):
        values |= personal_values(path.read_bytes().decode("ascii"))
    return values


def test_health_and_unknown_addresses(address):
    assert get(f"{address}/health")[0] == 200
    for path in ("/data/tickets.json", "/data/files/alder.edi", "/../data/tickets.json", "/nothing"):
        with pytest.raises(urllib.error.HTTPError) as refused:
            get(address + path)
        assert refused.value.code == 404


def test_the_servers_answers_hold_no_personal_value(address):
    everything = b"".join(get(address + path)[1] for path in server.routes()).decode()
    values = original_values()
    assert len(values) > 100
    # Birth dates written as the placeholder are ours, not a person's.
    assert not [v for v in values if v in everything]


def test_the_seven_files_on_disk_are_the_ones_the_generator_makes():
    rows, files = generate.tickets()
    assert json.loads((server.ROOT / "data" / "tickets.json").read_text()) == rows
    for name, text in files.items():
        assert (server.ROOT / "data" / "files" / name).read_bytes().decode("ascii") == text


def test_covering_a_file_changes_no_finding(tmp_path):
    for seed in SEEDS.values():
        files, answers = generate.count_set(seed)
        for name in files:
            files[name]["text"] = cover(files[name]["text"])
        (tmp_path / "files.json").write_text(json.dumps(files))
        (tmp_path / "answers.json").write_text(json.dumps(answers))
        assert "COUNT found=56 stopped=0" in node_test("checks.test.js", env={"COUNT_SET": str(tmp_path)})


def test_nothing_personal_in_the_line_or_the_texts(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("Node is not installed, so the JavaScript was not tested")
    (tmp_path / "served.json").write_bytes(server.tickets_answer())
    (tmp_path / "personal.json").write_text(json.dumps(sorted(original_values())))
    node_test("safety.test.js", env={"SERVED": str(tmp_path / "served.json"), "PERSONAL": str(tmp_path / "personal.json")})


def test_a_script_tag_in_a_name_never_leaves_the_server():
    _rows, files = generate.tickets()
    text = files["alder.edi"]
    name = text.split("NM1*IL*1*")[1].split("*")[0]
    hostile = text.replace(f"NM1*IL*1*{name}*", "NM1*IL*1*<script>alert(1)</script>*", 1)
    assert "<script>" in hostile
    assert "<script>" not in cover(hostile)
