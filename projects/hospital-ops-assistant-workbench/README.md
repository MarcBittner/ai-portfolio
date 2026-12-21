# hospital-ops-assistant-workbench

A small workbench for the work of putting an AI operations assistant into a hospital: choose the workflow that pays off, run it as a conversation the code controls, then tune it with regression and A/B tests until it stops breaking.

**Live:** https://hospital-ops-assistant-workbench-demo.tanglement.ai. The hospital, patient, slots and systems are made up. Nothing is really booked or sent.

## Try this (about three minutes)

1. **Find the workflow.** Tick which hospital systems are connected (scheduling API, texting, voice, referral CRM, payer portal). The ranking only offers workflows the client can run today, scored by staff hours saved and clinical risk. Untick texting and watch the leader change.
2. **Run it.** The top pick is referral scheduling outreach. Say yes, give the date of birth 03/14/1962, pick a slot, confirm. Then try a casual reply ("yeah that's me", "the tuesday one") on **v1**, then on **v2**. Ask whether insurance covers it. Say you have chest pain. Restart with the booking system down. Every turn shows the step, the intent, the system calls and whether a model was used.
3. **Tune it.** Run the 12 scripted conversations on both versions. v1 breaks on casual wording, coverage questions, ordinals in words and a request for a person. The breakdown table lists the exact replies that failed. v2 fixes them, and the page checks that nothing passing in v1 now fails.

## Why it is built this way

- **The conversation is a graph, not a prompt.** Five steps (greet, verify, offer, preference, confirm) plus an end state. Code decides every transition and every call to the scheduling and referral systems.
- **A model may only label.** When v2 does not understand a reply, it can ask a model to pick one of the intents the current step accepts. Any other output is ignored. The page says whether a model answered or the code did.
- **Safety first.** Stop requests and urgent symptoms are checked before anything else, in every step, in every version.
- **Failures are visible.** A booking system error ends in a handoff to staff with the failed call shown, not a made-up confirmation.
- **Tuning is measured.** Pass rate, fallback rate, turns to booking and regressions come from running the suite, not from typed numbers.

## Run it

    pip install -e .[dev]
    pytest -q
    PYTHONPATH=src uvicorn opsflow.api:app --port 8080

Set `LLM_GATEWAY_URL` to turn on the model labelling for unclear replies.

## Technical details

Python 3.11, FastAPI, one static page. `engine.py` is the state machine and intent detection; `evaluate.py` runs scenarios and the A/B comparison; `opportunities.py` ranks workflows; `llm.py` calls the shared gateway and never raises. Conversation state travels with each request and is validated server side. Tests cover each transition, the safety paths, the model guard, ranking, and the API.
