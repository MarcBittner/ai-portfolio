"""One process, three HTTP servers: the connector in public, the two stand-ins on loopback only."""

import secrets
import threading

from waitress import create_server

from . import standins, web
from .clients import OldClient, TrackerClient
from .connector import Connector
from .demo import Demo


class Running:
    def __init__(self, port, host="127.0.0.1"):
        keys = {name: secrets.token_urlsafe(24) for name in ("connector", "member", "clerk")}
        self.tracker = standins.Tracker({keys["connector"]: standins.CONNECTOR_ID, keys["member"]: standins.MEMBER_ID})
        self.oldsystem = standins.OldSystem({keys["connector"]: standins.CONNECTOR_NAME, keys["clerk"]: "clerk"})
        tracker_url = self.serve(self.tracker, "127.0.0.1", 0)
        old_url = self.serve(self.oldsystem, "127.0.0.1", 0)
        self.connector = Connector(TrackerClient(tracker_url, keys["connector"]),
                                   OldClient(old_url, keys["connector"]))
        demo = Demo(self.connector, tracker_url, old_url, keys["member"], keys["clerk"])
        # An action holds a thread while its messages arrive on other threads, so actions are fewer than threads.
        demo.busy = threading.BoundedSemaphore(4)
        self.url = demo.hooks = self.serve(web.application(demo), host, port, threads=16)

    def serve(self, app, host, port, threads=8):
        server = create_server(app, host=host, port=port, threads=threads, max_request_body_size=65536, ident=None)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        self.__dict__.setdefault("servers", []).append((server, thread))
        return f"http://127.0.0.1:{server.effective_port}"

    def stop(self):
        for server, _ in self.servers:
            server.close()

    def wait(self):
        self.servers[-1][1].join()


def start(port=8080, host="127.0.0.1"):
    return Running(port, host)
