# clinic-automation-builder

![clinic-automation-builder](docs/screenshot.png)

Clinics lose hours to the same follow-ups: a client misses a session, a card fails, a screening score comes back high. This demo lets a clinic build that follow-up itself ("when X happens in a client's record, do Y"), and runs it so that a bad day at a provider never means a client gets the same text three times or silently gets nothing.

**Live:** https://clinic-automation-builder.demo.tanglement.ai (fictional clients; nothing is really sent or charged)

## Try it (about three minutes)

1. The page opens with a missed-session rule already built and run. Press **Draft the rule** to have a model draft it from the sentence. The page says who drafted it.
2. Under **Run it, and break it**, press **Same webhook delivered three times**: one run, each action once.
3. Press **Worker crashes mid-step**: the text had already left. The step is repeated with the same key and the provider drops the copy.
4. Press **Message provider is down**. The clinic gets a plain sentence about what did not happen. Press **Retry**.
5. Press **Failed payment** at the top. The card is not charged until a person presses **Approve**.
6. Press **Something it must refuse**, then **Run the checks** at the bottom.

## Why it is built this way

- **The model drafts, code decides.** A draft is saved only if every trigger, condition and action is on the allowed list and the trigger agrees with what was asked. Otherwise fixed rules answer and the page says so.
- **No surprises before switching on.** A new rule is replayed against a sample month of events: how often it fires and how often it will ask for approval.
- **Failures are for the customer to read.** A run that gives up says what was done, what was not, and that retrying is safe.
- **Money and the medical record need a person.** Those two actions always wait.

## Technical details

Python 3.11, FastAPI, one static page. No database: state is in memory and bounded, and time is simulated so retry delays show without waiting.

| File | What it holds |
| --- | --- |
| `catalog.py` | Allowed triggers, conditions and actions, and the validator |
| `builder.py` | Plain English to a rule: refusals, model call, checks, fixed-rules fallback |
| `engine.py` | Event runner: dedupe by event id, an idempotency key per step, rate-limit and backoff retries, approval holds, loop cut-off, dry run |
| `evals.py` | The checks shown on the page |

In production the in-memory pieces would become a queue (for example Sidekiq on Redis) and PostgreSQL rows with a unique key on (rule, event). The provider here is a stand-in that honours idempotency keys; one that does not would need a send ledger written before the call.

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn automate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to turn the model on.
