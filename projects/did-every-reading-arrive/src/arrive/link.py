"""The store's end of the wire: a socket on this machine only, one JSON message per line."""

import json
import socketserver
import threading

from arrive.store import Receiver


class _Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        for line in self.rfile:
            m = json.loads(line)
            confirmed = self.server.receiver.receive(m["run"], m["truck"], m["seqs"])
            self.wfile.write((json.dumps({"confirmed": confirmed}) + "\n").encode())


class Link(socketserver.ThreadingTCPServer):
    daemon_threads = True

    def __init__(self, receiver: Receiver):
        super().__init__(("127.0.0.1", 0), _Handler)
        self.receiver = receiver
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def port(self) -> int:
        return self.server_address[1]
