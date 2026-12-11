# practice-waitlist-automation

![practice-waitlist-automation](docs/screenshot.png)

Software at the doctor's or dentist's office is often dated, and the front desk spends its day on busy-work: a patient cancels, someone works down the waitlist by phone, someone else remembers to send the reminder. This demo is a variant of [clinic-automation-builder](../clinic-automation-builder) aimed at that patient experience. The practice states the rule once in plain English ("when a patient cancels, offer the slot to the waitlist and text them to rebook"), a model drafts it, code checks it, and the run survives duplicate webhooks, crashes and a provider outage without a patient getting the same offer twice.

**Live:** https://practice-waitlist-automation.demo.tanglement.ai (fictional patients; nothing is really sent or charged)

## Try it (about three minutes)

1. The page opens with a cancellation rule: a cleaning visit is cancelled, the open slot is offered to the waitlist, the patient gets a text to rebook, and the front desk gets a task. Press **Draft the rule** to have a model draft it from the sentence. The page says who drafted it.
2. Under **Run it, and break it**, press **Same webhook delivered three times**: one run, each action once, so the waitlist gets one offer.
3. Press **Worker crashes mid-step**: the offer had already left. The step is repeated with the same key and the provider drops the copy.
4. Press **Message provider is down**. The practice gets a plain sentence about what did not happen. Press **Retry**.
5. Press **Failed payment** at the top. The card is not charged until a person presses **Approve**.
6. Press **Something it must refuse**, then **Run the checks** at the bottom.

## Why this fits a staff full-stack role on a patient-experience product

- It is the product shape: a modern layer that plugs into a practice's legacy system and takes over scheduling busy-work, with online booking, reminders, an automated waitlist and payments as the events it reacts to.
- One person owns the whole slice: Python and FastAPI service, the rule catalog and validator, the event runner, and the page the front desk uses.
- AI is used where it helps and boxed in where it could hurt: the model turns a sentence into a rule; tested code decides whether that rule can run, and anything touching money or the medical record waits for a person.
- The failure modes are the ones a practice notices: a patient offered the same slot twice, or silently offered nothing.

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

In production the in-memory pieces would become a job queue and PostgreSQL rows (the waitlist ranked in SQL by visit type, provider and time window) with a unique key on (rule, event). The provider here is a stand-in that honours idempotency keys; one that does not would need a send ledger written before the call.

```bash
pip install -e '.[dev]'
pytest -q
PYTHONPATH=src uvicorn automate.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to turn the model on.
