import json
from datetime import datetime
from pathlib import Path

layers = [line.split() for line in Path("image/layers.txt").read_text().splitlines()]
Path("out/image.json").write_text(json.dumps({
    "built_at": datetime.now().isoformat(timespec="seconds"),
    "layers": [{"name": name, "digest": digest} for name, digest in layers],
}, indent=2) + "\n")
