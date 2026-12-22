import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from phimask import WITHHELD, MaskingFilter
from phimask.__main__ import main

SECRET = "3GH5TU7WY22"


class Stub(BaseHTTPRequestHandler):
    def do_POST(self):
        lines = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["lines"]
        body = json.dumps({"lines": [line.replace(SECRET, "[MBI]") for line in lines]}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def url():
    server = HTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()


def record(msg, *args, exc_info=None):
    return logging.LogRecord("t", logging.ERROR, __file__, 1, msg, args, exc_info)


def test_filter_masks_message_and_traceback(url):
    try:
        raise ValueError(f"no member {SECRET}")
    except ValueError as ex:
        rec = record("lookup failed for %s", SECRET, exc_info=(type(ex), ex, ex.__traceback__))
    assert MaskingFilter(url, "claims-intake").filter(rec)
    out = logging.Formatter().format(rec)
    assert SECRET not in out and "[MBI]" in out and "ValueError" in out


def test_filter_fails_closed():
    rec = record("mbi=%s", SECRET)
    MaskingFilter("http://127.0.0.1:1", "claims-intake", timeout=0.2).filter(rec)
    assert rec.getMessage() == WITHHELD


def test_check_command(url, tmp_path, capsys):
    log = tmp_path / "app.log"
    log.write_text(f"ok\nmbi={SECRET}\n")
    assert main([str(log), "--url", url, "--team", "claims-intake"]) == 1
    assert SECRET not in capsys.readouterr().out
    log.write_text("ok\n")
    assert main([str(log), "--url", url, "--team", "claims-intake"]) == 0
