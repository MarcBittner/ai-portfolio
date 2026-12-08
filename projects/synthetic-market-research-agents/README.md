# Synthetic market research agents

Agents run a small research study from start to finish: choose who to ask, interview them, code the answers, simulate the market, and write a report. A decision (here, a monthly price) can be tested before anyone commits to it. The respondents are fictional.

**Live:** https://synthetic-market-research-agents.demo.tanglement.ai

## Try it (about three minutes)

1. **Clean study.** Open the page and press *1. Clean study*. A panel of 12 is sourced, interviewed and coded. *Findings* shows intent, the deciding factors and a simulated adoption rate for a $14 monthly plan.
2. **Vague respondents.** Press *2*. Some answers say nothing useful ("depends on the week"). The codebook does not guess; those rows show *unplaced*. If a language model is reachable it is asked to place them and each suggestion is checked. Otherwise set a theme yourself in *Interviews*; the override is saved and appears in *Audit*.
3. **Refusal.** Press *3*. A request for respondents' home addresses is refused before any model is called.
4. **Simulation.** Open *Simulation*: adoption by price with a 90% band. Approve or reject the proposed launch price; the decision is logged.
5. **Verifier.** Tick *inject a faulty model draft*, run again, open *Report*. The draft cites a respondent who does not exist and states two figures the code never computed. Both sentences are struck and the reason is shown.
6. **Eval.** *Eval* shows the theme coder's accuracy per class on hand-labelled answers and the drift check. It gives the same numbers every time.

## Why it is built this way

- **Code computes every number.** Intent, percentages, adoption and the best price come from tested code. A model may only narrate.
- **A model's output is checked, not trusted.** Cited respondent ids must exist, stated figures must equal computed ones, and the codebook theme must be a known one. Anything else is dropped and shown.
- **Honest labels.** The page says which tier answered (free model, small model, or none). The gateway's offline text is never used as an answer.
- **Interviews are simulated.** Respondents are fictional personas and their answers are written from templates, not by a model, so the whole study is reproducible. The model is used where it adds something: placing vague answers and narrating the report.
- **Humans stay in the loop.** Unplaced answers go to a person, and a launch price is proposed, approved or rejected, and audited.

## Run it

```
pip install -e ".[dev]"
PYTHONPATH=src pytest -q
PYTHONPATH=src python -m mrs.evaluate      # offline eval, exits 1 below the gate
PYTHONPATH=src uvicorn mrs.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to a deployed shared LLM gateway to turn the model on; without it everything still runs.

## Technical details

- **Stack:** Python 3.11, FastAPI, SQLite (overrides and audit), a single static page. One container, `$PORT`, `GET /health`, 256 MB, no external database.
- **Panel:** 70 synthetic respondents in 5 segments; a quota sample proportional to a population mix (largest remainder), seeded.
- **Interview:** three questions; intent (1 to 5) is computed from the respondent's willingness to pay against the tested price; the maximum price is extracted from free text by regex.
- **Coding:** keyword codebook over six themes with a confidence score; ties and no-hit answers are unplaced. Model suggestions (`ID: theme` lines) are accepted only for ids that were asked about and themes in the codebook.
- **Simulation:** 30 resamples of 400 buyers drawn from the panel with post-stratification weights; each buyer is aware with p=0.6, adopts if price is at most their stated maximum times a lognormal jitter (sigma 0.12), then a 0.5 stated-to-actual haircut. Parameters are assumptions in `simulate.py`, not estimates.
- **Verifier:** per sentence, unknown ids and unmatched figures (tolerance 0.06 or 0.5%) remove the sentence. Small whole numbers up to the panel size are allowed as counts.
- **Guardrail:** regex rules before any model call (personal details, minors, medical claims, fake testimonials); panels under 8 are escalated.
- **Eval:** 42 hand-written labelled answers (theme coder, per class, gate 90%) and 10 sentences for the drift check. The coder's misses are the vague answers a model is meant to handle.
- **LLM:** shared free gateway (`projects/llm-gateway`), identical prompts are cached there; `x_label` is shown in the UI.
- **Limits:** the respondent pool is synthetic, so the simulation shows the method, not a market forecast.
- **Tests:** `tests/test_core.py` (19 tests), covering the panel, extraction, coding, guardrail ordering, verifier, override persistence, audit, simulation determinism and the eval gate.
