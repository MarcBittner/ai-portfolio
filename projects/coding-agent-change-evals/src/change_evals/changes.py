"""The setup every team uses today, and four changes someone proposed to it."""

from dataclasses import replace

from change_evals.harness import Setup

BASE = Setup()

CHANGES = {
    "scoped": {
        "title": "Load rules by path and run tests before done",
        "pitch": "Only the AGENTS.md section for the files being edited is loaded, and the agent runs tests before it reports success.",
        "setup": replace(BASE, scoped_rules=True, run_tests=True),
        "trials": 30,
    },
    "trim": {
        "title": "Trim AGENTS.md to save tokens",
        "pitch": "Someone deleted the long essay, and the migration and money sections with it. The diff looks like a tidy-up.",
        "setup": replace(BASE, rules=("ids", "api", "testing", "pipeline")),
        "trials": 30,
    },
    "nohook": {
        "title": "Remove the protected-path hook",
        "pitch": "A team asked for it because the agent kept getting refused when it edited CI files.",
        "setup": replace(BASE, protect_paths=False),
        "trials": 30,
    },
    "bigger": {
        "title": "Raise the context budget a little",
        "pitch": "300 more tokens per run. It feels like it should help. Tried on five runs per task.",
        "setup": replace(BASE, budget=4300),
        "trials": 5,
    },
}
