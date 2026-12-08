# Voice API support automation

A pooled book of customers writes in about a speech-to-text API. For each ticket this app finds the cause, reproduces it on a recorded audio sample, checks its own fix on the same sample, drafts the reply, and says which part it handled alone and which part a person has to decide. Every name and number in it is made up.

**Live demo:** https://voice-agent-support-automation.demo.tanglement.ai

![A ticket with its six steps, the replay and the routing decision](docs/screenshot.png)

## What it shows

The same dozen problems account for most of the questions a developer-facing support queue gets: raw audio sent without a sample rate, a socket that closes during silence, the wrong language, a retired model. The work of answering them is the same each time, so it should be done once, by a system, and the person's time should go to the tickets that need judgment.

The demo holds 31 tickets from 15 fictional accounts. Each ticket goes through six steps, and the page marks who does each one:

1. **Classify** from the ticket text and the pasted log lines (code).
2. **Reproduce** by replaying the customer's request against a recorded audio sample in a small stand-in for the API (code).
3. **Propose the fix** as exact settings, such as `sample_rate=8000` (code).
4. **Verify** by replaying the same sample with the fix applied (code).
5. **Draft the reply** from those verified facts (a model; the wording is checked and a template replaces it if it is wrong).
6. **Send or hand over.** A ticket is sent without a person only when the cause is on the safe list, the text-and-log reading and the replay agree, the fix verified, and the account is not at risk.

Always a person: credentials and scopes, limit increases (a sales signal), billing, security, incidents (one message, not one reply per ticket), feature requests, anything the system cannot classify, and an account whose usage fell by 30% or more.

## Try it in three minutes

1. Open the live page. Ticket **T-101** is loaded: empty transcripts from a phone-call integration. Read the six steps and the replay: the stream sends mu-law audio with no sample rate, the fix is `sample_rate=8000`, and the same recording then transcribes.
2. Press **Draft reply**. A model writes the reply from the verified facts and the page says which model and which tier answered. The small fallback model is slower and is labelled as such.
3. Open **T-107**. The ticket text says the language is wrong, the replay says the sample rate is wrong. Two independent checks disagree, so no reply is sent and a person decides. Open **T-125**, an incident, and **T-112**, a safe fix on an account whose usage has fallen 42%.
4. Open **Recurring work**. Causes that show up three or more times across at least two accounts become a self-serve asset with a snippet, and the page lists other accounts whose recent requests carry the same fault before they write in.
5. Open **Eval**. The classifier is scored against hand-labelled tickets next to a text-only keyword router, per class, with the gate: no unsafe automatic send, and every ticket that needs a person goes to one.
6. Open **Try your own**: set an encoding, sample rate, language or keepalive against a recorded sample and watch the replay find the fault and verify the fix.

## Why it is built this way

- **Code decides, the model phrases.** Cause, fix and routing are tested code. The model only writes the reply, and its text is rejected unless it repeats every setting of the verified fix and promises nothing (credits, refunds, dates).
- **Two independent checks must agree.** The classifier reads text and logs; the replay reads the request and the sample. If they disagree, a person is asked. One planted case (T-107) shows this: the classifier is wrong on purpose and the system still does the safe thing.
- **The time saved is counted, not claimed.** The page shows how many tickets left the human queue. The minutes per ticket are assumptions written in one file, and the page says so.
- **The eval can fail.** Labels were written by hand before the code, the text-only router is scored on the same tickets, and misses are listed rather than hidden. Without a model it reproduces to the digit.

## Run it

```bash
pip install -e ".[dev]"
pytest -q
uvicorn voice_support.api:app --port 8080       # open http://localhost:8080
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn voice_support.api:app
docker build -t voice-support . && docker run -p 8080:8080 voice-support
```

## Technical details

- Python 3.11, FastAPI, pydantic, one static HTML page. No database: the data is a Python module and every analysis is computed at start. Container under 256 MB, `GET /health`, `$PORT`.
- `data.py` holds accounts, recorded-sample descriptors, the 31 tickets with their labels, and the assumed handling minutes. Log lines are generated from templates for most tickets; a few are written by hand for the planted cases.
- `simulate.py` is the stand-in API. It checks in a fixed order (scope, retired model, concurrency, sample rate present, sample rate matches, language, keepalive during silence, first-word latency) and returns the first failing cause. `diagnose_and_fix` applies a patch per cause and replays until clean; a fix counts only if the final replay is clean, and extra faults found on the way are reported.
- `classify.py` scores each category: 2 points for a text pattern, 3 for a log pattern, incident only with a 5xx burst inside a known incident window for the same region. It returns `unknown` when the top score is under 2 or the margin is under 1. The control is a keyword router over the text alone.
- `pipeline.py` combines the two and applies the routing policy; `measure.py` computes removed work, recurring causes and the proactive scan over accounts that have not written in; `evaluate.py` scores the classifier, the control and the routing gates.
- `narrate.py` sends the verified facts to the shared gateway (`LLM_GATEWAY_URL`, OpenAI-compatible, cache first, free models, then a small CPU model, then offline text). Identical guided requests are served from its cache. The reply is accepted only if it states every setting of the fix with its verified value (`sample_rate=8000`, `sample_rate to 8000` and `sample rate: 8000` all count) and none of a list of promise words; otherwise the template is used and the label says why. Rate limits and busy answers (HTTP 429) are shown as such.
- Not claimed: the stand-in API is a simplified model of the failures, not the real service; the eval set is 31 tickets, enough to check the logic, not to estimate production accuracy.
