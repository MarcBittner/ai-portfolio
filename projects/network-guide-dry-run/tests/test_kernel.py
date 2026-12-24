"""The model against what a real Linux kernel did with the same commands (lab/record.py)."""
import json
from pathlib import Path

import pytest

from guiderun.host import Host
from guiderun.trace import ssh_login

RECORD = json.loads((Path(__file__).parent / "kernel_record.json").read_text())["cases"]


@pytest.mark.parametrize("name", RECORD)
def test_the_model_does_what_the_kernel_did(name):
    host = Host(uplink="wan0", private="lan0", private_up=False)
    for n, row in enumerate(RECORD[name]):
        at, line = ("app", row["command"][6:]) if row["command"].startswith("@app1 ") else ("gateway", row["command"])
        r = host.run(line, at)
        said = f"command {n + 1}: {row['command']}"
        assert r.kind != "skipped", said
        assert r.ok == row["ok"], f"{said}: {r.output}"
        if row["error"] and "syntax" not in row["error"] and "garbage" not in row["error"]:
            assert r.output.splitlines()[0] == row["error"], said
        if "received" in row:
            assert r.received == row["received"], said
        assert ssh_login(host).ok == row["ssh"], said
