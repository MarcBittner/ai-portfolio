from pathlib import Path

_here = Path(__file__).parent
RUNBOOK = (_here / "runbook.yaml").read_text()
RUN = (_here / "run.json").read_text()
ROWS = (_here / "rows.csv").read_text()
NOW = "2026-03-18T06:40"
BAD_LINE = {"file": "quillan.csv", "line": 130, "text": "CALL"}
