import json
import shutil
import threading
import urllib.error
import urllib.request

import pytest
from test_sort import OAT

from postsort import app


@pytest.fixture
def serve():
    servers = []

    def start(folder=OAT):
        server = app.make_server(0, folder)
        servers.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def call(path, body=None):
            data = body if body is None or isinstance(body, bytes) else json.dumps(body).encode()
            try:
                with urllib.request.urlopen(urllib.request.Request(base + path, data), timeout=10) as r:
                    return r.status, r.read().decode()
            except urllib.error.HTTPError as e:
                return e.code, e.read().decode()

        return call

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def test_health_page_and_the_main_action(serve):
    call = serve()
    assert call("/health")[0] == 200
    assert "Sort last week" in call("/")[1]
    status, body = call("/api/sort?choice=earned")
    got = json.loads(body)
    assert status == 200 and len(got["posts"]) == 12
    assert got["headline"].startswith("Your most watched TikTok video was mostly bought: 1,080,000 of its 1,294,650")
    assert got["count"]["cases"] == 96 and "bought_called_hit" in got["count"]
    assert "Claude" in got["note_source"]


def test_the_choice_moves_groups_headline_and_note(serve):
    call = serve()
    one, two = (json.loads(call(f"/api/sort?choice={c}")[1]) for c in ("earned", "total"))
    assert one["headline"] != two["headline"] and one["note"] != two["note"]


def test_evidence_of_one_post(serve):
    got = json.loads(serve()("/api/post?choice=earned&id=w01")[1])
    assert got["ad_start_h"] == 26 and got["series"][0]["age_h"] == 6 and got["series"][0]["normal"]
    assert got["fields"][0]["sources"][0]["url"].startswith("https://")


def test_input_fault_of_one_post_is_not_turned_into_zero(serve):
    got = json.loads(serve()("/api/post?choice=earned&id=w04")[1])
    assert got["bought_share"] is None
    assert got["earned_low"] is None and got["bought"] == 312156


def test_release(serve):
    call = serve()
    assert call("/api/release", {"choice": "earned", "name": "Tester", "accepted": []})[0] == 409
    status, body = call("/api/release", {"choice": "earned", "name": "Tester", "accepted": ["s3"]})
    assert status == 200 and "nothing was sent" in body.lower()


@pytest.mark.parametrize("path,body,status", [
    ("/api/sort?choice=nope", None, 422),
    ("/api/post?choice=earned&id=zz", None, 404),
    ("/api/release", b"not json", 422),
    ("/api/release", b"[1]", 422),
    ("/api/release", {"choice": "earned", "name": "x" * 5000, "accepted": []}, 422),
    ("/nothing", None, 404),
    ("/../pyproject.toml", None, 404),
])
def test_bad_requests_are_refused(serve, path, body, status):
    assert serve()(path, body)[0] == status


def test_a_broken_file_is_named_and_recovers_when_put_back(serve, tmp_path):
    shutil.copytree(OAT, tmp_path / "b")
    path = tmp_path / "b" / "week" / "facebook_ads.json"
    good = path.read_text()
    path.write_text("{")
    call = serve(tmp_path / "b")
    status, body = call("/api/sort?choice=earned")
    assert status == 422 and "facebook_ads.json" in body
    path.write_text(good)
    assert call("/api/sort?choice=earned")[0] == 200
