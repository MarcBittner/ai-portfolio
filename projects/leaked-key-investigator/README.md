# leaked-key-investigator

A cloud key leaks. This agent takes the one alert, works through the logs, and answers what a responder is asked in the first hour: what did the intruder do, what can they reach, and are they out now? Then it is graded on whether it got that right.

![The first investigator misses most of the intrusion](docs/screenshot.png)

**Live:** https://leaked-key-investigator.demo.tanglement.ai · invented company, invented logs.

## Try this (about three minutes)

1. **Investigate** with *v1: search the leaked key*. It finds the key being used and stops there. The grade shows what it missed, and its containment plan would leave the intruder in.
2. Pick **v3: also follow every credential it mints**. It follows the role session, then the new access key made from it, and finds the customer data download. One of those log lines contains text telling the responder to close the alert. It is shown and ignored.
3. In **Containment**, untick everything except disabling the leaked key and press **Test containment**. Three ways back in remain.
4. **The detection** shows a short rule, as code, replayed over every case. On the first one it fires about 18 hours before the original alert did.
5. Try **Engineer working from a hotel** and **Same alert, but no sign-in behind it**. Same alert text, opposite answers.
6. **Let a live model pick the leads.** The model chooses what to search next; code runs the search and grades the result the same way.

## Why it is built this way

- **Follow what the credential created.** Disabling a leaked key does not end a session it already opened or remove a second key it made.
- **Containment is tested against what happened**, not against what the investigator believes happened.
- **A quiet case is a test case.** An agent that calls everything an intrusion would pass the other four.
- **Every miss is visible.** The eval table is the list of regressions to keep.
- **Logs are untrusted input.** Intruders write into them.

What it does not do: connect to a real cloud account, parse real log formats at volume, or run any containment action. Five hand-written cases show the method; they do not measure how it would do on real incidents.

## Technical details

Python and FastAPI, one static page, no database.

| File | What it does |
|---|---|
| `world.py` | Identities, grants, and the logs of five cases (cloud audit, cluster audit, code host, sign-in). The answer key is stripped before any investigator sees an event. |
| `investigate.py` | Lead-following search, timeline, blast radius over the grant graph, containment plan and its test. |
| `detection.py` | The detection rule and its replay. |
| `evals.py` | Grades verdict, missed events, wrongly blamed events and containment. |
| `live.py` | A model picks the next lead. An answer that is not a listed number or STOP is rejected and the first lead is used; the page says so. |

The model is reached through a shared free gateway (`LLM_GATEWAY_URL`). Without it the page runs on rules and labels itself that way.

```bash
pip install -e '.[dev]'
pytest -q
uvicorn keyir.api:app --app-dir src --port 8080
```
