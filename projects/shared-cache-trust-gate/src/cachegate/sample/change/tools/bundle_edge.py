import json
import os
from pathlib import Path

edge = json.loads(Path("deploy/edge.json").read_text())
edge["origin"] = f"https://gateway.{os.environ['REGION']}.internal"
Path("out/edge.json").write_text(json.dumps(edge, indent=2) + "\n")
