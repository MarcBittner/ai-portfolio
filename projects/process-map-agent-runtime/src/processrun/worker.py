"""One worker process: `python -m processrun.worker <run_id>`."""

from __future__ import annotations

import asyncio
import os
import sys

from .engine import execute
from .store import Store

if __name__ == "__main__":
    asyncio.run(execute(Store(), sys.argv[1], os.getpid(), float(os.environ.get("PACE", "1.0"))))
