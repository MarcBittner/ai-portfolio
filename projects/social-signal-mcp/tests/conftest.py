import os

os.environ.pop("LLM_GATEWAY_URL", None)

import pytest  # noqa: E402

from signalmcp.state import STATE  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_state():
    STATE.reset()
    yield
