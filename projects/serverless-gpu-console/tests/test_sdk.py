import socket
import threading
import time

import pytest
import uvicorn

from gpu_console import api
from gpu_console.sdk import ApiError, Client


@pytest.fixture()
def base(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    api.store.reset()
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(api.app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    t.join(5)


def test_sdk_round_trip(base):
    c = Client(base)
    ep = next(e for e in c.endpoints() if e["name"] == "product-shots")
    handle = c.endpoint(ep["id"])
    assert handle.run_sync({"prompt": "x"}, gap_s=600)["coldStart"] is True
    prop = handle.advise()
    handle.apply(prop["id"])
    assert handle.undo()["config"] == ep["config"]


def test_sdk_surfaces_http_errors(base):
    ep = Client(base).endpoints()[0]
    with pytest.raises(ApiError) as e:
        Client(base, "demo-admin-b").endpoint(ep["id"]).advise()
    assert e.value.status == 404
