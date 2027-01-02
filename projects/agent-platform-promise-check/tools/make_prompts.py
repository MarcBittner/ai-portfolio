"""Write the batch files the recording helpers read: ten requests each, without the expected answers."""

import sys
from pathlib import Path

from promisecheck import prompts
from promisecheck.catalog import AGENTS, requests

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
reqs = requests()
for n in range(4):
    batch = reqs[n * 10:(n + 1) * 10]
    lines = "".join(f"[{r['id']}] {prompts.request_line(r)}\n" for r in batch)
    text = (
        "Two steps. Do each request on its own.\n\n=== STEP 1: sort ===\n" + prompts.sort_instructions()
        + "\n=== STEP 2: fill in, for the agent you chose in step 1 ===\n" + prompts.fill_instructions()
        + "".join(prompts.tool_list(a) for a in AGENTS) + "When you chose none in step 1, calls is empty.\n"
        + "\n=== REQUESTS ===\n" + lines
        + '\nReply form: one JSON object, request id to {"sort": <step 1 answer>, "fill": <step 2 answer>}.\n'
    )
    (out / f"batch{n + 1}.txt").write_text(text)
    print(out / f"batch{n + 1}.txt", len(text))
