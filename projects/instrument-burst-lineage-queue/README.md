# instrument-burst-lineage-queue

Lab instruments dump results all at once. This shows what it takes to store every one exactly once, keep the app fast for scientists while that happens, and still answer "where did this sample come from, and who looked?"

**Live:** https://instrument-burst-lineage-queue.demo.tanglement.ai (all data is made up).

![The burst, with every protection on](docs/screenshot.png)

## Try it (about three minutes)

1. The page runs a burst of 1,200 instrument results on load: consumers crash, the database errors, instruments resend. Nothing is lost or duplicated and user requests do not wait. Below the totals: queue lag over the run, and the dead-letter queue with the reason each file was set aside.
2. Press **Turn all protections off and run**. Results go missing, duplicates appear, users wait behind the backlog and bad files loop forever. The table names each root cause and fix. Switch them back on one at a time.
3. Press **Draft the incident note with AI**. A note that leaves a finding out, or states a number the run did not produce, is held back.
4. Under **Ask about a sample**, press **Ask**. The answer cites the records it used. Press **Try another lab's sample**: nothing is returned and the model is never called.
5. Press **Try to edit the log**, then **Run the checks**.

## Why it is built this way

- **A queue delivers at least once.** So the consumer acknowledges only after the write, and the database refuses a second row for the same instrument run.
- **People should not queue behind machines.** User requests have their own queue and two reserved consumers. The burst takes a little longer to drain; nobody notices.
- **Permissions come before the model.** The sample trace is filtered by lab first. What the model never saw it cannot leak.
- **Code decides, the model words.** Wrong citations or invented numbers fall back to an answer written by code.

## Run it

```bash
pip install -e ".[dev]"
uvicorn burstlab.api:app --port 8080    # set LLM_GATEWAY_URL to use a model
pytest -q
python -m burstlab.evaluate             # per-class checks, exits 1 on a miss
```

## Technical details

- Python 3.11, FastAPI, one static page, no database server. One container, 192 MB.
- `queue.py` models the broker on SQLite with a simulated clock: unacknowledged messages are redelivered, retries back off, and a message goes to the dead-letter state after five attempts. The unique index and the counts are real SQL; time and failures are simulated, with a fixed seed.
- `lineage.py` is a nine-node sample graph and a hash-chained audit log held in memory.
- `ai.py` calls a shared free model gateway and checks the reply: record ids must be inside the caller's trace, numbers must appear in the cited records, and a failed quality check cannot be described as a pass. These checks are narrow; they do not prove the prose is right.
- Not here: a real broker, sign-in (the user picker stands in for it), durable storage, or more than one process.
