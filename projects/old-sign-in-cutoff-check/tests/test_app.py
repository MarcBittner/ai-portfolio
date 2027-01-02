"""The page's data: the sentence, the move between choices, and what must never show."""

import json
import re
import threading
from http.server import ThreadingHTTPServer
from urllib.request import urlopen

from cutoff.server import Handler, respond
from cutoff.view import view


def get(choice):
    status, _, body = respond(f"/api/check?choice={choice}")
    assert status == 200
    return json.loads(body)


def test_the_sentence_moves_with_the_choice():
    first, third = get(1), get(3)
    assert first["headline"].startswith("2 clients can take the update. At 3 something stops: 9")
    assert "6 of them gave no warning" in first["headline"]
    assert third["compare"] == ("Before: 2 clients ready, 9 things stop. Now: 5 ready in 3 waves, "
                                "1 on hold, 1 exception.")
    assert not first["plan"] and len(third["plan"]) == 5


def test_the_client_on_hold_is_never_done():
    for choice in (1, 2, 3):
        summit = view(choice)["rows"][-1]
        assert summit["answer"] == "Hold" and summit["items"] and summit["hold"]["until"]
        assert "Summit" not in json.dumps(view(choice)["plan"])


def test_every_silent_unknown_names_the_trial():
    for row in view(1)["rows"]:
        for item in row["items"]:
            if item["verdict"] == "not_known":
                assert "before the update" in " ".join(item["proof"]["notes"])


def test_no_raw_values_in_visible_text():
    for choice in (1, 2, 3):
        text = json.dumps(view(choice))
        assert not re.search(r"\b(null|None|undefined|old_password|old_asker|not_seen)\b",
                             text.replace('"hold": null', "").replace('"scripts": {}', ""))


def test_a_wrong_request_is_refused_not_crashed():
    assert respond("/api/check?choice=7")[0] == 422
    assert respond("/api/check?choice=abc")[0] == 422
    assert respond("/nothing")[0] == 404
    assert respond("/../data/answer_key.csv")[0] == 404


def test_health_and_page_over_a_real_socket():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        assert urlopen(base + "/health", timeout=10).status == 200
        page = urlopen(base + "/", timeout=10).read().decode()
        assert "150 accounts and devices" in page and "made up" in page
    finally:
        server.shutdown()
        server.server_close()


def test_the_numbers_beside_the_sentence_add_up():
    assert "Only 8 of them stop. 1 more would stop that the log never showed" in get(1)["alarms"]
