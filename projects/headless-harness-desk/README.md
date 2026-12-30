# Headless harness desk

A test harness that lives inside an editor runs when one person presses a button. This one runs a
Gherkin spec from a queue, separately for two customers, survives the loss of its worker, scores how
stable each scenario is and says whether the spec may be promoted.

The insurers, their rules and the quote service under test are invented. Nothing is connected to a
real system.

**Live demo: [headless-harness-desk.demo.tanglement.ai](https://headless-harness-desk.demo.tanglement.ai)**

## Try it

1. Under **Unknown sentences** press **Propose a match**, then **Accept this match**.
2. Press **Queue a run** and, while it runs, **Kill the worker**. The log shows where the next worker resumed.
3. The gate is blocked: one scenario is flaky. Change `800 ms` to `1200 ms`, save and run again, or set it aside with a reason.
4. Switch the customer. Specs, matches, runs and gate are separate.

## How it works

- `spec.py` reads the Gherkin subset: Background, Scenario, Given, When, Then, And, But.
- `steps.py` holds the known sentences and the quote service under test. Partner latency is drawn from a
  seed made of tenant, run, repeat and scenario, so a resumed step gives the same answer.
- `store.py` is the queue in SQLite. Each step is committed with the run's cursor. The run served longest
  ago goes first.
- `mapper.py` proposes a match for an unknown sentence: a language model when one is configured, word rules
  otherwise. The answer must be a step in the library, and a person accepts it before it runs.
- `gate.py` promotes only when the newest run of this exact spec has at least 10 repeats and every
  scenario that counts passed every time. One flaky scenario at 60 % or better can be set aside.

## Limits

One worker process, a step library of seven sentences, no browser driving, and the queue file is lost
when the server restarts. A shared service for real use would put the queue in a database server and
run many workers.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn harness.api:app --app-dir src --port 8080
```
