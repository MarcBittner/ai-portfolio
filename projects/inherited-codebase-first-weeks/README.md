# inherited-codebase-first-weeks

You join an established software company as its lead engineer. The code is ten years old, one person knows how to deploy it, and customers still want features this week. This demo shows what to fix first, what ships alongside it, and how to let a coding agent change a billing rule without changing anyone's bill by accident.

**Live:** https://inherited-codebase-first-weeks.demo.tanglement.ai (three made-up companies: Rails, .NET and PHP).

## Try this (about 3 minutes)

1. Pick **Boarding-kennel bookings**. The scan lists what the repository is missing and the file that shows it.
2. Read the **six weeks**. Each week fixes one thing and ships one customer request. The deploy comes first, then tests around the code about to change. Coding agents come last, once there is something to check their work.
3. Press **Run patch B**. It adds the requested late-fee waiver and also "tidies" the rounding. It is blocked, with the exact bills that would have changed. **Patch A** ships.
4. Press **Write my week-one note to the GM**. A model writes it in plain language; code rejects invented numbers and promises. The page says which model answered.
5. Paste your own `git ls-files` output into step 5.

## Why it is built this way

- **No rewrite.** The first tests record what the code does today, including the odd parts, so a change can be compared against it.
- **The gate runs the code.** A patch is judged by what it charges on the recorded inputs, not by how reasonable it reads.
- **Order follows dependencies.** Staging needs a repeatable deploy; agents need tests and CI.
- **Code decides, the model words.** Scan, plan and verdicts are tested functions.

## Run locally

```bash
cd projects/inherited-codebase-first-weeks
./run.sh setup
./run.sh serve     # http://127.0.0.1:8062
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, one static page. No database. One container, `GET /health`.
- `scan.py` applies rules to a map of path to file contents. With pasted paths only, committed secrets and CI contents are not judged.
- `plan.py` holds the step order and dependencies.
- `pin.py` runs today's rule and each patch over a grid of inputs and compares with the requested behaviour. The patches are prepared examples, written in Python; the demo does not execute code supplied by visitors or by a model.
- `note.py` calls an OpenAI-compatible gateway (`LLM_GATEWAY_URL`); without one it uses a template.
- `evalrun.py` runs the labelled cases shown on the page, including a repaired repository that must show no gaps. The cases and rules were written together, so this guards against regressions and is not a measure of accuracy on real repositories.
