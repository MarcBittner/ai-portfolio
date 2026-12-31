# Prior authorization intake line

A small tool for one problem: authorization requests arrive from systems with no API, a model should
clear the simple ones fast, and nothing may be lost, guessed or written twice.

**Live:** https://pa-intake-serving-line.demo.tanglement.ai

All members, codes and requests are made up. The model is a short set of fixed weights and the old
system is a table in memory: both are stand-ins, and time is simulated.

## What you can do

- Send EDI-style 278 segments, a fixed-width extract or faxed form text, and see a named error for a bad field.
- Process the queue, then approve or hold what went to nurse review.
- Turn on a model outage, a slow model or a worker that stops after a write.
- Replay dead letters.
- Compare batch sizes against a latency budget.

## Choices and their limits

- **The model approves or hands over, never denies.**
- **A file with a wrong trailer count is held whole.** A bad record also holds its whole input.
- **Repeats are recognised by member, procedure code and request number.** A correction sent under the same three is skipped.
- **After three failed calls in a row the breaker opens.** It closes when a later run finds the model answering.
- **State is per browser session and in memory.** A restart empties it, and one session holds at most 200 requests.

## Run it

```bash
pip install -e ".[dev]"
pytest && ruff check .
uvicorn paline.api:app --port 8080
```
