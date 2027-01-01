"""The process that does a run. The server starts it, kills it and starts it again.

    python -m refundrun.worker <folder> <run id>
"""

import os
import signal
import sys
import time
from pathlib import Path

from . import harness, model


def main() -> None:
    folder, run_id = Path(sys.argv[1]), int(sys.argv[2])
    # Recorded answers come back at once. The pause makes a run long enough to stop by hand.
    pace = float(os.environ.get("REFUNDRUN_PACE", "0.12"))
    kill_at = int(os.environ.get("REFUNDRUN_KILL_AT", "0"))
    writes = 0

    def boundary(_label: str) -> None:
        nonlocal writes
        writes += 1
        if writes == kill_at:
            os.kill(os.getpid(), signal.SIGKILL)
        time.sleep(pace)

    harness.run(folder, run_id, model.Recorded(), boundary)


if __name__ == "__main__":
    main()
