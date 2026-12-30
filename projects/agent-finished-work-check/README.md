# Did the agent do the work?

An agent's last message says the job is done. This grades the run by the records it leaves behind, then says
whether a change to the agent is proven to finish more work.

Every task, business, person and run is made up. No language model runs on the page.

**Live demo: [agent-finished-work-check.demo.tanglement.ai](https://agent-finished-work-check.demo.tanglement.ai)**

## Try it

1. **Grade one run**: untick a step, keep the "done" message and grade it: false success.
2. **Compare two agents** with 2 trials per task: not enough evidence.
3. Run 40 trials: the version that re-reads its records ships; the shorter memory summary is held.
4. Copy the recommendation memo.

## How it works

- `grading.py` replays a run's actions on the starting records. A run passes only if every wanted record is
  right, the remembered rule is kept and nothing else is damaged.
- Both agents draw the same random numbers for each task and trial, so runs are compared in pairs: exact sign
  test, 95% interval of the difference, and a rough count of trials still needed (80% power).
- Limits: runs are simulated from stated error chances in `content.py`, so the figures describe the method and
  no real agent. Trials of one task are treated as independent. The claim of success is read by a word list.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn workcheck.api:app --app-dir src --port 8080
```
