"""One long-lived PowerShell process; starting pwsh per request is too slow on a small host."""

import json
import os
import selectors
import shutil
import subprocess
import threading
from pathlib import Path

SCRIPTS = Path(__file__).parent / "ps"
MARK = "@@result@@"


class PowerShellError(RuntimeError):
    pass


class Worker:
    def __init__(self, timeout: float = 60):
        self.timeout = timeout
        self.lock = threading.Lock()
        self.proc: subprocess.Popen | None = None

    def _start(self) -> None:
        exe = os.environ.get("PWSH") or shutil.which("pwsh")
        if not exe:
            raise PowerShellError("PowerShell (pwsh) is not installed")
        self.proc = subprocess.Popen(
            [exe, "-NoProfile", "-NonInteractive", "-File", str(SCRIPTS / "worker.ps1")],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            bufsize=0,
        )

    def stop(self) -> None:
        if self.proc:
            self.proc.kill()
            self.proc.wait()
            self.proc = None

    def run(self, ticket: str, action: str, environment: dict) -> dict:
        request = json.dumps({"ticket": ticket, "action": action, "environment": environment}) + "\n"
        with self.lock:
            if self.proc is None or self.proc.poll() is not None:
                self._start()
            try:
                self.proc.stdin.write(request.encode())
                reply = self._read()
            except (OSError, PowerShellError):
                self.stop()
                raise
        if not reply["ok"]:
            raise PowerShellError(reply["error"])
        return reply

    def _read(self) -> dict:
        buffer = b""
        with selectors.DefaultSelector() as selector:
            selector.register(self.proc.stdout, selectors.EVENT_READ)
            while True:
                if not selector.select(self.timeout):
                    raise PowerShellError("PowerShell did not answer in time")
                chunk = self.proc.stdout.read(65536)
                if not chunk:
                    raise PowerShellError("PowerShell stopped")
                buffer += chunk
                *lines, buffer = buffer.split(b"\n")
                for line in lines:
                    if line.startswith(MARK.encode()):
                        return json.loads(line[len(MARK) :])
