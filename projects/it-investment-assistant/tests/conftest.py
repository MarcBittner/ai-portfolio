import os

import pytest

os.environ["EMBEDDINGS"] = "hashed"
os.environ.pop("LLM_GATEWAY_URL", None)

from itadvisor import data  # noqa: E402
from itadvisor.graph import parse  # noqa: E402


@pytest.fixture
def graph():
    return parse(**data.exports())
