"""1,000 real streams against the running service, opened at the same time."""
import asyncio
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
N = 1000


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def one(port, i):
    body = b'{"request": "train"}' if i % 2 else b'{"request": "stay"}'
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    started = time.monotonic()
    writer.write(b"POST /api/live HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nConnection: close\r\n"
                 + f"X-Visitor: {i:032x}\r\nContent-Length: {len(body)}\r\n\r\n".encode() + body)
    text = (await reader.read()).decode()
    writer.close()
    events = [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]
    return text.split()[1], events[-1]["verdict"], "approved" if i % 2 else "held", time.monotonic() - started


def test_a_thousand_sessions_at_once(tmp_path):
    pytest.importorskip("resource")
    port = free_port()
    env = os.environ | {"PYTHONPATH": str(SRC), "PORT": str(port), "DATA_DIR": str(tmp_path)}
    env.pop("LIVEYES_GATEWAY_URL", None)
    server = subprocess.Popen([sys.executable, "-m", "liveyes"], env=env)
    try:
        for _ in range(100):
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                break
            except OSError:
                time.sleep(0.1)

        async def all_of_them():
            return await asyncio.gather(*(one(port, i) for i in range(N)))

        results = asyncio.run(all_of_them())
        status = Path(f"/proc/{server.pid}/status")
        peak = next((x for x in status.read_text().splitlines() if x.startswith("VmHWM")), "") if status.exists() else ""
        waits = sorted(r[3] for r in results)
        print(f"\n{N} streams: p50 {waits[N // 2]:.2f}s p95 {waits[int(N * .95)]:.2f}s max {waits[-1]:.2f}s {peak}")
        assert all(code == "200" and got == want for code, got, want, _ in results)
    finally:
        server.terminate()
        server.wait(10)
