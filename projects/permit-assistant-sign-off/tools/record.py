"""Record a Claude model's replies once, while building. Each turn is asked from its saved prompt alone."""
import json
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from permitdesk import agent, planners, store
from permitdesk.data import MESSAGES


class Ask:
    source, model = "recorded", "Claude (Sonnet)"

    def __init__(self, message_id):
        self.message_id, self.turns = message_id, []

    def next(self, history):
        prompt = planners.prompt_for(self.message_id, history)
        with tempfile.TemporaryDirectory() as empty:
            reply = subprocess.run(
                ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""],
                input=prompt, capture_output=True, text=True, timeout=180, cwd=empty, check=True).stdout.strip()
        self.turns.append({"prompt": prompt, "reply": reply})
        return planners.parse(reply)


for message_id in sys.argv[1:] or MESSAGES:
    visit, ask = store.Visit(), Ask(message_id)
    run = agent.start(visit, message_id)
    agent.loop(visit, run, ask)
    tape = {"recorded_on": datetime.now(UTC).date().isoformat(), "model": ask.model, "turns": ask.turns}
    (planners.RECORDED / f"{message_id}.json").write_text(json.dumps(tape, indent=1) + "\n")
    print(message_id, run["status"], [s["tool"] for s in run["steps"]], run["problem"])
    print("   ", run["reply"])
