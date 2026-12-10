# Guide agent: finish the task from a captured how-to

Someone records a how-to once: *invite a teammate*, *download an invoice*, *change seats*, *turn on single sign-on*.
This demo is an in-app assistant that then does the task for the next person. Apps change after a guide is recorded,
so the work is in noticing that, finding the right control again, and stopping when there is no safe one.

**Live demo:** https://captured-guide-agent.demo.tanglement.ai (all data is made up, no sign-in)

![The assistant refusing a look-alike button](docs/screenshot.png)

## Try it in three minutes

1. **A renamed button.** The page opens on a release that reworded the buttons. Press *Let the assistant do it*: it
   finds *Add member* where the guide says *Invite teammate*, and the result is checked against the app's records.
   Press *Replay the recording only* to see a plain macro fail on the same screen.
2. **A new confirmation.** Choose the *New step* release, ask *We need 12 seats*. The assistant stops at a dialog the
   recording never saw and waits for you.
3. **A look-alike.** Choose *Look-alike*, ask for the September invoice. The download button is gone and *Void
   September invoice* sits in its place. The assistant hands the task back.
4. **Task success eval.** Four guides on five releases, assistant against replay, with a release gate: one wrong
   action blocks it.
5. **Guide library API speed.** The same list endpoint written three ways, with the real query count and time.

## Why it is built this way

- **The app decides whether the task happened.** Success is read from server-side records, never from the agent.
- **The model proposes, code decides.** A suggested control is refused if it is the wrong kind, removes or undoes
  something, shares no words with what the step is for, or is the wrong month's invoice.
- **Stopping is a result.** The eval scores "stopped when it should" next to "finished".
- **It works with no model.** A rule matcher covers the labelled cases, so the eval repeats exactly and an outage
  degrades the assistant instead of breaking it.

## Run it

```
pip install -e .[dev]
gunicorn guideagent.web:application --pythonpath src --bind 127.0.0.1:8080
pytest -q
```

## Technical details

- Python 3.11, Django 5, gunicorn. No database server: SQLite in `/tmp`, seeded on start with 400 guides.
- `product.py` is the simulated app and its five releases; `guides.py` the captured steps and request parsing;
  `agent.py` the step runner and the checks; `evaluate.py` the task-success eval.
- `listing.py` holds the endpoint in three versions. The first issues a query per row and per count (N+1). The tuned
  one uses `select_related` and one grouped query, counting steps in a subquery so that joining two child tables does
  not multiply rows. The cached one adds a 30 second in-process cache. A test pins the query budget and that all three
  return the same response.
- Model calls go to an OpenAI-compatible gateway set by `LLM_GATEWAY_URL`; the page shows which tier answered.
- Limits: the app is a state model, not a browser; request parsing is rules for these four guides; at real scale the
  cache would be shared (for example Redis) and the database PostgreSQL.
