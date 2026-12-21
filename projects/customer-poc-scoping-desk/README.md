# customer-poc-scoping-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A scoping desk for the architect who takes the first technical call with a customer. Paste the notes from that call. The desk pulls out the mission, the constraints and the decision criteria, each with the sentence it came from. It compares four candidate architectures in a trade study, names the technical spikes that would settle what the notes leave open, and drafts a proof-of-concept charter: scope, interfaces, success criteria and work packages for the Solutions Engineers who will run it. A language model may suggest extra discovery questions and phrase the summary; it never decides a score, a spike or a scope.

The worked example is a customer moving a legacy signal-processing chain (MATLAB, C, Ada) onto embedded hardware, where the code has to be provably equivalent to the old one. All call notes are synthetic.

**Live:** https://customer-poc-scoping-desk-demo.tanglement.ai

## Try it in three minutes

1. Press **1. Radar signal chain, MATLAB prototype to embedded GPU**. Discovery finds the source language, the target, the 10-week timeline and the hard constraints (air-gapped, hard real-time, bit-exact or toleranced, certification evidence), each with its quote. The decision criteria are weighted from how the customer talked: they said they prefer the lowest schedule risk, so schedule weighs more than raw speed.
2. In the trade study, option C (a model-assisted port checked by tests only) is eliminated before scoring because the environment allows no hosted service. Option B is eliminated because a hand rewrite cannot show bit-exact equivalence. A and D are scored; the sensitivity line says whether any single weight change would flip the leader.
3. Read the spikes. Each has a question, a time-box in days and an exit criterion, for example whether generated code holds 5 ms per frame on the target.
4. Read the charter. Six kernels fit 10 weeks of two Solutions Engineers. Press **scope this one** on option D to see the charter change.
5. Press **2. Ada flight-control routines**. Ada is not a supported input for options A and D, so the leader is marked unproven and a spike is added to test it. Shorten the timeline in the notes to 4 weeks and press scope again: the charter cuts the kernel count and says so.
6. Press **3. Thin notes from a first meeting**. Almost nothing is stated, so the desk answers with the questions to ask on the next call instead of a guess.
7. Press **Ask the model for extra questions and a summary**. The label says which tier answered. A question is kept only if its quote is really in the notes; a summary is kept only if every number in it is in the computed facts.

## Why it is built this way

- **Discovery before architecture.** A fact the notes do not state becomes a question, never an assumed value.
- **Hard constraints remove options before any scoring**, so a high score cannot hide a disqualifier.
- **Weights come from the customer's words**, shown with the quote, and the sensitivity check says how fragile the recommendation is.
- **Spikes are the cheapest way to settle a doubt**, each with an exit criterion that can fail.
- **The charter is sized to the capacity the timeline allows.** It says what was cut, and which success measures the customer set and which are proposed.
- **The demo runs with no model at all.** Discovery, trade study, spikes and charter never call one.

## Run it

```bash
cd projects/customer-poc-scoping-desk
pip install -e ".[dev]"
pytest
PYTHONPATH=src uvicorn pocdesk.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page. `GET /health`, `GET /api/samples`, `POST /api/scope` (notes, optional `pick` A to D), `POST /api/assist`, `GET /api/eval`.
- `discover.py` rule-based extraction with quotes; `tradestudy.py` candidate catalogue, hard-constraint elimination, weighted score, sensitivity and spikes; `charter.py` capacity model (2 engineers at 80 percent, 3 days per kernel plus fixed work); `llm.py` gateway client with the validators; `evaluate.py` checks the pipeline against hand-written expectations for each sample (`/api/eval`).
- Candidate scores are a fixed catalogue for the demo, not measurements. Real engagements replace them with the architect's own judgement and spike results.
- The gateway is read from `LLM_GATEWAY_URL`; without it the page says plainly that only the rule-based result ran.
