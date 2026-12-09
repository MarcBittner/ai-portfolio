# fund-ai-readiness-triage

The first week of an AI lead at an investment firm, on one page: is the firm ready, which requests should be piloted, do the vendors' terms hold up, and what goes in the next 90 days.

Live: https://fund-ai-readiness-triage.demo.tanglement.ai

![Triage of a fund's requests](docs/screenshot.png)

## What it shows

- **Readiness.** Twelve questions across data, governance, security, workflow, people and vendors give a stage and a list of missing controls.
- **Triage of requests.** Paste what people asked for in plain words. A model reads each request; code puts it in a lane: pilot now, pilot with a reviewer, controls first, ask first (only the model thinks it would act on its own), or not now. Software that would trade or move money on its own is refused.
- **Vendor terms.** Four hard requirements (no training on firm data, 30-day deletion, single sign-on, audit log), each answered with the sentence it rests on. Silence counts as a fail.
- **90-day plan.** Missing controls first, then pilots by estimated hours, and a note to the managing partner whose figures are written by code.

## Try it (about 3 minutes)

1. On **Readiness**, keep the fictional hedge fund: no data policy, no approver.
2. On **Triage requests**, press *Triage these requests*. Earnings transcripts can start now; expert network notes wait on controls; the agent that places orders is refused. Try to approve it, then approve a "controls first" item without a reason.
3. On **Vendor terms**, review the second tool, then switch to the first.
4. On **90-day plan**, read the plan and have the model add the request for approval.
5. Go back to **Readiness**, set the two governance answers to *in place*, and triage again: items move.
6. On **Eval**, see where the keyword rules read a request as safer than it is.

## Why it is built this way

The expensive mistake in this setting is sensitive data in the wrong tool, or software acting on money with nobody approving. So lanes and gates are plain tested code. The model reads free text and may only make a reading stricter (one exception: it cannot turn a request that says "public" into internal); its vendor claims need a sentence from the terms; in the note it writes only the request for approval, and any number or promise there is rejected. If no model answers, the page says so and shows the rules-only result.

## Technical details

Python 3.11, FastAPI, one static page. No database; the firms and vendors are fictional and decisions live in memory until restart.

```bash
pip install -e '.[dev]'
pytest -q
python -m readiness_desk.evalrun            # rules, per class
python -m readiness_desk.evalrun --model    # model + rules, needs LLM_GATEWAY_URL
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn readiness_desk.api:app --port 8080
```

`LLM_GATEWAY_URL` takes any OpenAI-style endpoint; set `LLM_MODEL` if it needs a model name.

| File | Role |
|---|---|
| `firms.py` | questions, three fictional firms and their requests |
| `assess.py` | scores, stage, controls needed per data class |
| `triage.py` | rule reading, merge with the model, lanes |
| `vendors.py` | terms requirements and verdicts |
| `roadmap.py` | 30/60/90 plan and the code-written note |
| `llm.py` | gateway client and checks on model output |
| `evalrun.py` | sixteen labelled requests, scored per class |

Limits:

- The rules are keyword patterns written alongside most of the samples. On those 16 requests they get both labels right on 12 and read 4 labels as safer than they are. The eval is a regression gate, not an accuracy claim.
- One run with the model reading too (qwen2.5-3b on CPU): labels read as safer than they are fell from 4 to 1, but both labels were exactly right on only 9 of 16, because the model over-reads. It is a second pair of eyes, not a better classifier.
- The server rebuilds every lane from the memo. Model readings are sent back by the page and can only tighten; a caller that leaves them out gets the rules-only lane.
- Hours saved are the stated weekly hours x 46 weeks x an assumed 40%. Measure before believing it.
- The shared gateway runs a small model that can be wrong. That is why it can only tighten a reading.
- There is no sign-in; the decision log is a demonstration, not a record.
