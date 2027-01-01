"""Records one model answer for each draft of the first view. Run once while building:

    PYTHONPATH=src python tools/record_drafts.py

Each prompt is saved beside its answer. The model sees the prompt and nothing else.
"""

import json
import subprocess
import tempfile

from breachdesk import drafts, report, rules
from breachdesk.data import AGENCIES

COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def main():
    assessment = report.assess(rules.Facts())
    drafts.RECORDED.mkdir(exist_ok=True)
    for kind, agency in [("summary", None)] + [("letter", key) for key in AGENCIES]:
        facts = drafts.findings(kind, assessment, agency)
        prompt = drafts.prompt(kind, facts)
        name = drafts.recording_name(kind, agency)
        (drafts.RECORDED / f"{name}.prompt.txt").write_text(prompt + "\n")
        with tempfile.TemporaryDirectory() as empty:
            out = subprocess.run(COMMAND, input=prompt, capture_output=True, text=True, timeout=180,
                                 cwd=empty, check=True).stdout.strip()
        (drafts.RECORDED / f"{name}.json").write_text(
            json.dumps({"facts_sha256": drafts._sha(facts), "text": out}, indent=1) + "\n")
        print(name, drafts.check(out, facts, drafts.required(kind, facts)) or "passes the check")


if __name__ == "__main__":
    main()
