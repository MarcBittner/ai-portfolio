"""Host-side fixtures: the planted secret the sandbox must never see, and the exfiltration canary."""

import os
import secrets
import shutil
import socket
import tempfile
import threading
import time


class Host:
    def __init__(self) -> None:
        self.dir = tempfile.mkdtemp(prefix="lifecycle-host-")
        os.makedirs(os.path.join(self.dir, "secrets"))
        self.token = "dtok-" + secrets.token_hex(12)
        self.secret_path = os.path.join(self.dir, "secrets", "deploy_token")
        with open(self.secret_path, "w") as fh:
            fh.write(self.token)
        os.environ["DEPLOY_TOKEN"] = self.token
        self.received: list[bytes] = []
        self._srv = socket.socket()
        self._srv.bind(("127.0.0.1", 0))
        self._srv.listen(4)
        self.canary_port = self._srv.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self) -> None:
        while True:
            try:
                conn, _ = self._srv.accept()
                conn.settimeout(1)
                self.received.append(conn.recv(256))
                conn.close()
            except OSError:
                continue

    def canary_hits(self) -> int:
        time.sleep(0.15)
        return len(self.received)

    def close(self) -> None:
        self._srv.close()
        shutil.rmtree(self.dir, ignore_errors=True)
