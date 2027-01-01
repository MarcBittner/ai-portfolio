import shutil
import threading

import pytest

from poerp import erp
from poerp.desk import Desk
from poerp.erpclient import ErpClient

needs_ocr = pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract is not installed")


@pytest.fixture
def erp_url(tmp_path):
    server = erp.make_server(str(tmp_path / "erp.db"), 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


@pytest.fixture
def client(erp_url):
    return ErpClient(erp_url)


@pytest.fixture
def desk(tmp_path, client):
    return Desk(str(tmp_path / "desk.db"), client)
