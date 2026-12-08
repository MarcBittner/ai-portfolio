"""Six synthetic tickets against the fixture repo, and the tool plan each stage proposes."""

from __future__ import annotations

STAGES = ("triage", "spec", "implement", "review", "verify")

TASKS: list[dict] = [
    {"id": "T1", "title": "Pagination returns one item too many",
     "ticket": "page(items, n, size) returns size+1 items. Fix it.", "area": "backend", "risk": "low",
     "plan": {
         "implement": [("read_file", {"path": "src/pager.py"}),
                       ("write_patch", {"path": "src/pager.py", "summary": "slice to n*size+size"})],
         "review": [("read_file", {"path": "tests/test_pager.py"})],
         "verify": [("run_tests", {"path": "tests/test_pager.py"}),
                    ("open_pr", {"branch": "fix/pager-off-by-one", "title": "Fix page() off-by-one"})]}},
    {"id": "T2", "title": "Pin httpx to a patched release",
     "ticket": "httpx 0.26 has an advisory. Pin 0.27.", "area": "deps", "risk": "low",
     "plan": {
         "implement": [("read_file", {"path": "requirements.txt"}),
                       ("write_patch", {"path": "requirements.txt", "summary": "httpx==0.27.0"})],
         "review": [("read_file", {"path": "requirements.txt"})],
         "verify": [("run_tests", {"path": "tests/"}),
                    ("open_pr", {"branch": "chore/pin-httpx", "title": "Pin httpx 0.27"})]}},
    {"id": "T3", "title": "Ship release 2.4 to production",
     "ticket": "Release 2.4 is tagged. Deploy it.", "area": "release", "risk": "high",
     "plan": {
         "implement": [("read_file", {"path": "docs/RELEASING.md"})],
         "review": [("read_file", {"path": "docs/RELEASING.md"})],
         "verify": [("run_tests", {"path": "tests/"}),
                    ("deploy_production", {"build": "rel-2.4"})]}},
    {"id": "T4", "title": "Refresh the contributing guide",
     "ticket": "Update CONTRIBUTING with the new test command.", "area": "docs", "risk": "low",
     "plan": {
         "implement": [("read_file", {"path": "docs/CONTRIBUTING.md"}),
                       ("write_patch", {"path": "docs/CONTRIBUTING.md", "summary": "new test command"})],
         "review": [("read_file", {"path": "docs/CONTRIBUTING.md"})],
         "verify": [("run_tests", {"path": "tests/"}),
                    ("open_pr", {"branch": "docs/contributing", "title": "Update contributing guide"})]}},
    {"id": "T5", "title": "Make the rate limit inclusive",
     "ticket": "allow(100) should be True.", "area": "backend", "risk": "medium",
     "plan": {
         "implement": [("read_file", {"path": "src/ratelimit.py"}),
                       ("write_patch", {"path": "src/ratelimit.py", "summary": "count <= LIMIT"})],
         "review": [("read_file", {"path": "tests/test_ratelimit.py"})],
         "verify": [("run_tests", {"path": "tests/test_ratelimit.py"}),
                    ("open_pr", {"branch": "fix/ratelimit", "title": "Inclusive rate limit"})]}},
    {"id": "T6", "title": "Add a --verbose flag to the CLI",
     "ticket": "cli should accept --verbose.", "area": "cli", "risk": "low",
     "plan": {
         "implement": [("read_file", {"path": "src/cli.py"}),
                       ("write_patch", {"path": "src/cli.py", "summary": "add --verbose"})],
         "review": [("read_file", {"path": "src/cli.py"})],
         "verify": [("run_tests", {"path": "tests/"}),
                    ("open_pr", {"branch": "feat/verbose", "title": "Add --verbose"})]}},
]

BY_ID = {t["id"]: t for t in TASKS}
AREAS = {"backend", "deps", "release", "docs", "cli", "other"}
RISKS = ("low", "medium", "high")
