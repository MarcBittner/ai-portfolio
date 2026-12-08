import os
import socket
import threading
import time

import pytest

os.environ.update({"LLM_MODE": "offline", "OLLAMA_BASE_URL": "http://127.0.0.1:9",
                   "MCP_FORGE_TRANSPORT": "memory"})
for _key in ("ANTHROPIC_API_KEY", "OPENROUTER_API_KEY", "OPENAI_API_KEY"):
    os.environ.pop(_key, None)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def http_server():
    import uvicorn

    from mcp_forge.api import create_app

    port = free_port()
    server = uvicorn.Server(uvicorn.Config(
        create_app(), host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "uvicorn did not start"
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


def fake_secret(prefix: str = "sk-", n: int = 32) -> str:
    return prefix + "a1B2" * (n // 4)
