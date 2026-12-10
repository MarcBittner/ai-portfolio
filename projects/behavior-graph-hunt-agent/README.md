# behavior-graph-hunt-agent

![A hunt lead with its behavior graph, evidence and backtested detection](docs/screenshot.png)

A hunting agent for the attacker who is already inside, using a valid account and no malware. There is no signature to match. What gives it away is that this person, in this company, has never done this before, and neither has anyone on their team.

**Live:** https://behavior-graph-hunt-agent.demo.tanglement.ai · every person and event is invented.

## Try this (about three minutes)

1. Leave the first hypothesis selected and press **Run hunt**. Four steps run in parallel over the behavior graph.
2. Click **priya**. Three red lines in the graph are things nobody in finance has ever touched, at 2 a.m., moving about twelve times her normal volume. Each claim points at events in the table.
3. Click **dana**. Also something new, but the whole engineering team started using it the same week, so it is explained and not alerted.
4. Back on priya, press **Explain it**. A language model words the finding; if it cites an event that is not in the evidence, its answer is thrown away.
5. Press **Write the detection and backtest it**. The rule from this hunt is replayed over every earlier day and compared with a plain "alert on anything new" rule.
6. Press **Mark as expected**. The behavior joins the baseline and the lead disappears.

## Why it is built this way

- **Normal is learned per person and per team.** A new relationship in the graph matters only when peers do not explain it.
- **Hunts start from a hypothesis.** The hypothesis picks which steps run; each step answers one question and returns event ids.
- **Code decides, the model words it.** Scores, verdicts and the rule are plain tested code, so they can be replayed.
- **A detection is measured before it ships.** The backtest judges each day using only what came before it.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn behaviorhunt.api:app --app-dir src --port 8080
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to have a model write the explanations. Without it the page says that code wrote them.

## Technical details

- Python 3.11, FastAPI, one static page. No database: the graph is rebuilt from a seeded event log.
- `world.py` generates 30 days of activity with one planted intrusion and three benign look-alikes (a team adopting a new service, a person travelling, a weekly night backup).
- `graph.py` holds the baseline: identity-to-resource edges, usual hours, countries, devices and daily volume.
- `hunt.py` runs the steps in a thread pool, merges signals into scores, draws the graph, writes the rule and backtests it.
- `narrate.py` checks every event id the model cites against the finding's evidence.
- Limits: the data is synthetic and the backtest has one planted intrusion, so it shows the method, not a detection rate.
