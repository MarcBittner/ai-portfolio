import json
import threading
import urllib.error
import urllib.request

import pytest

from swapalarm.app import make_server


@pytest.fixture(scope="module")
def base():
    server = make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def get(url):
    with urllib.request.urlopen(url, timeout=20) as response:
        return response.status, response.read()


def test_page_health_and_replay(base):
    assert get(f"{base}/health")[0] == 200
    assert b"Replay the day" in get(base + "/")[1]
    result = json.loads(get(f"{base}/api/replay?share=4")[1])
    assert result["alarm"]["kind"] == "warranty" and "customer_times" not in result
    trace = json.loads(get(f"{base}/api/trace/{result['example']['number']}.otlp.json")[1])
    assert trace["resourceSpans"][0]["scopeSpans"][0]["spans"]


@pytest.mark.parametrize("path", ["/api/replay?share=7", "/api/replay", "/api/trace/999999.otlp.json", "/../pyproject.toml"])
def test_bad_input_is_refused(base, path):
    with pytest.raises(urllib.error.HTTPError) as error:
        get(base + path)
    assert error.value.code in (404, 422)
