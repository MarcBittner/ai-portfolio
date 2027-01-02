import sys
from pathlib import Path

# The server ships inside the plugin folder, so that the folder works on its own.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "plugin" / "server"))
