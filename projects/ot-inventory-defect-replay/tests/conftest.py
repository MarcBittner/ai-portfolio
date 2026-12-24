import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent.parent

binary = ROOT / "consumer"
if "REPLAY_BIN" not in os.environ:
    subprocess.run(["go", "build", "-o", str(binary), "."], cwd=ROOT, check=True)
    os.environ["REPLAY_BIN"] = str(binary)
