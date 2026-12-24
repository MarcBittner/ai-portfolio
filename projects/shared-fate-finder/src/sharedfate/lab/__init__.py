import sys
from pathlib import Path

# The sample service imports itself as `clinic`, like any service that is started from its own folder.
SAMPLE = str(Path(__file__).parents[1] / "sample")
if SAMPLE not in sys.path:
    sys.path.append(SAMPLE)
