# Commitment coverage explorer

A small product surface for people who buy cloud commitments. It shows how much of last month's bill a commitment covered, what it saved, what a new commitment would save, and what happens if usage falls. Every number opens to the formula and the inputs that produced it, and a language model can explain any number in plain English, but only with figures the math produced.

Live demo: https://commitment-coverage-explorer.demo.tanglement.ai

## Try it (3 minutes)

1. **Coverage today.** A one-year commitment of $26.00 an hour against 30 days of synthetic usage. Press "Show math" on Coverage to see covered spend over eligible spend. Press "Explain": the model writes one or two sentences, code checks that every dollar and percent figure in them came from the math, and the page shows which model tier answered or why the built-in sentence was used instead.
2. **Accuracy checks.** Under the table, five invariants run on every load (covered plus uncovered equals eligible spend, coverage and utilization stay between 0% and 100%, and so on).
3. **Plan a commitment.** Pick 30 days, 1 year or 3 years. The page searches commitment levels against the last 30 days and recommends the one with the highest net savings, with a savings curve. Move "usage drop" to 30% on the 3-year term and savings shrink; at 50% utilization falls below break-even and the page warns that the commitment would now lose money against on-demand.
4. **Flag and experiment.** The break-even hint sits behind a flag with three modes: off, on, and a stable 50/50 experiment. The experiment has a written hypothesis, a primary metric (accept rate) and a guardrail (share who checked the downside). Press "Accept recommendation" on the plan tab and the counts move.

"Reset" in the footer restores the start. All data is synthetic.

## Why it is built this way

- People commit real money on these numbers, so the numbers come from plain Python over integer cents, and each one carries its own formula and inputs. The model never computes a figure.
- A model sentence that states a figure the math did not produce is rejected and the rejected draft is shown, so the failure is visible rather than hidden.
- Changes to what users see ship behind a flag, and the experiment says up front what result would count as success and what must not get worse.

## Technical details

- Python 3.11, FastAPI, one static page with plain JavaScript and an inline SVG chart; in-memory state.
- `src/cce/domain.py`: seeded hourly usage for five services over 30 days (three commitment-eligible), a first-week batch job that inflates a naive average, and `simulate()`: a commitment of C per hour covers usage up to C / (1 - discount) each hour; unused commitment is still paid. Coverage, utilization, net savings, effective savings rate, break-even utilization (1 - discount), stress test and full-term exposure.
- `recommend()`: grid search in $0.50 steps over commitment levels; the pick maximises net savings on the observed hours, then is re-priced with usage scaled down by the chosen drop.
- `src/cce/explain.py`: OpenAI-compatible call to a shared gateway (`LLM_GATEWAY_URL`); the reply's tier and label are shown. Checks: the draft states the number being explained, every `$` or `%` figure is one of the metric's own figures, under 70 words. Otherwise the built-in sentence is used and labelled.
- `src/cce/experiment.py`: flag modes off / on / experiment, arm = SHA-256 of a browser cookie id, events exposed / accepted / stress_viewed, two-proportion z-tests for the primary metric and the guardrail, a minimum of 100 exposures per arm before any verdict. Counts start from seeded synthetic history.
- Tests: `pip install -e .[dev] && ruff check src tests && pytest -q`.
- Run: `docker build -t commitment-coverage-explorer . && docker run -p 8080:8080 commitment-coverage-explorer`. `GET /health` returns `{"ok": true}`.
