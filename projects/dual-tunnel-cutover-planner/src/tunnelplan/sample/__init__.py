import json
from pathlib import Path

HERE = Path(__file__).parent


def sample_package():
    p = json.loads((HERE / "package.json").read_text())
    for d in p["devices"]:
        d["config"] = (HERE / "configs" / f"{d['name']}.cfg").read_text()
    for c in p["changes"]:
        c["text"] = (HERE / "changes" / f"{c['device']}.txt").read_text()
    return p
