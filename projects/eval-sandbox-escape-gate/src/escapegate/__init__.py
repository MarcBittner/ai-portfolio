"""Gate a cyber eval sandbox: no way out, and the task still solvable."""

import os

# Inspect's trace file would otherwise grow on a shared server and keep what visitors send.
os.environ.setdefault("INSPECT_TRACE_LEVEL", "CRITICAL")
