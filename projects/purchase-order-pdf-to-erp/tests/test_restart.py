"""A real crash between the ERP write and the receipt, then a real restart."""

import os
import subprocess
import sys
from pathlib import Path

from poerp.desk import Desk

SCRIPT = """
import sys
from poerp.data import MAILS
from poerp.desk import Desk
from poerp.erpclient import ErpClient
desk = Desk(sys.argv[1], ErpClient(sys.argv[2]))
desk.receive("a", "m2", MAILS["m2"][1])
"""


def test_crash_after_the_erp_write_still_gives_one_order(tmp_path, client, erp_url):
    db = str(tmp_path / "desk.db")
    src = str(Path(__file__).parents[1] / "src")
    env = {**os.environ, "PYTHONPATH": src, "POERP_CRASH_AFTER_ERP": "1"}
    first = subprocess.run([sys.executable, "-c", SCRIPT, db, erp_url], env=env, timeout=60, check=False)
    assert first.returncode == 17
    assert len(client.orders("a")) == 1

    env.pop("POERP_CRASH_AFTER_ERP")
    again = subprocess.run([sys.executable, "-c", SCRIPT, db, erp_url], env=env, timeout=60, check=False)
    assert again.returncode == 0
    [order] = client.orders("a")
    desk = Desk(db, client)
    desk.flush("a")
    assert desk.order("a", "H2|QL-0913")["erp_number"] == order["number"]
    assert len(client.orders("a")) == 1
