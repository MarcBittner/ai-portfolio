import json
import threading
import urllib.error
import urllib.request

import pytest

from groupcheck.build import main
from groupcheck.server import make_server


@pytest.fixture(scope="module")
def address(tmp_path_factory):
    directory = tmp_path_factory.mktemp("data")
    patch = pytest.MonkeyPatch()
    patch.setenv("DATA_DIR", str(directory))
    main()
    server = make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    patch.undo()


def get(address, path):
    try:
        with urllib.request.urlopen(address + path, timeout=30) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def test_health_and_page(address):
    assert get(address, "/health")[0] == 200
    status, page = get(address, "/")
    assert status == 200 and "Check every group" in page


def test_limit_moves_groups_days_and_both_errors(address):
    five, ten, fifteen = (json.loads(get(address, f"/api/check?limit={n}")[1]) for n in (5, 10, 15))
    assert len({r["headline"] for r in (five, ten, fifteen)}) == 3
    assert five["run_days"] > ten["run_days"] > fifteen["run_days"]
    assert len({json.dumps(r["count"]["last"]["tool"]) for r in (five, ten, fifteen)}) == 3


def test_answer_is_four_lines_with_the_loss_as_a_range(address):
    lines = json.loads(get(address, "/api/check?limit=10")[1])["answer"]
    assert len(lines) == 4
    assert "Spanish speakers, with a change in trial starts between -" in lines[2]
    assert "tablet users" in lines[3] and "until 14 Feb 2027" in lines[3]


def test_other_limits_and_paths_are_refused(address):
    assert get(address, "/api/check?limit=12")[0] == 422
    assert get(address, "/api/check?limit=<script>")[0] in (400, 422)
    assert get(address, "/../../etc/passwd")[0] == 404


def test_the_sql_and_its_passed_tests_are_shown(address):
    sql = json.loads(get(address, "/api/sql")[1])
    assert "arg_min" in sql["models"]["users"]
    assert {t["status"] for t in sql["tests"]} == {"pass"}


def test_groups_with_different_days_get_their_own_end_dates(address):
    running = json.loads(get(address, "/api/check?limit=5")[1])["answer"][3]
    assert "to 17 Jan 2027" in running and "to 8 Aug 2027" in running
