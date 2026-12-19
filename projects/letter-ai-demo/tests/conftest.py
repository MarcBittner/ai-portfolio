import os

os.environ["API_LATENCY_MS"] = "0"
os.environ["STREAM_DELAY_MS"] = "0"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from revfloor.api import app  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def events(text: str) -> list[tuple[str, dict]]:
    import json

    out = []
    for block in text.strip().split("\n\n"):
        ev, data = block.split("\n", 1)
        out.append((ev.removeprefix("event: "), json.loads(data.removeprefix("data: "))))
    return out
