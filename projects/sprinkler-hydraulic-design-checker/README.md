# sprinkler-hydraulic-design-checker

Describe a fire-sprinkler piping layout in plain English, or load a drawing, and see whether it works: how much water pressure the system needs, whether the water supply can give it, which pipes are too small or too fast, and what to change. The calculation is ordinary tested code. The language model only reads the description and words the review, and everything it says is checked against the computed numbers.

**Live:** https://sprinkler-hydraulic-design-checker.demo.tanglement.ai

All data is made up and the tables are demo values. This is not a code-compliance tool and does not stand in for a licensed designer.

## Try this (about 3 minutes)

1. Press **Office floor: pipe too small**. The sentence becomes a layout: a plan view with a riser, a feed main and five branch lines of four heads. The page says how it read the sentence and which values it filled in by default.
2. Read the checks on the right. Supply passes, but **Pipe velocity** fails: the first pipe on two branch lines is 1 inch and carries too much water. Those pipes are red on the plan. Hover a pipe to see its flow and speed.
3. Press **Suggest fixes**. Code tries the next pipe size up where it helps most and shows each step with the new pressure needed and the supply margin. Press **Apply these sizes to the drawing** and the checks go green.
4. Press **Workshop: supply too weak**. Now the water supply cannot give the pressure the remote area needs. The fix list upsizes the riser and main one size at a time until the margin turns positive.
5. Press **Storage room: heads too far apart**. Pipe sizes cannot help: each head covers more floor than the hazard class allows, and the page says the layout itself must change.
6. Click any pipe on the plan, pick another size, press **Apply size and recalculate**. The whole system is recomputed.
7. Open **Drawing round trip (DXF)**, press **Export current layout**, then **Import and check**: the same layout comes back from a CAD-style file with the same result.
8. Tick the model box and press **Build layout and check it** again. The shared free model reads the sentence and words the review; the page names which model answered. Numbers it gives that are not in the text are dropped, and where it disagrees with the text-matching rules the rules win. Open **Eval** for the offline test table.

## Why it is built this way

An engineer who relies on a pressure number needs the same number every time, so the hydraulics are code with tests, not model output. The model is useful at the edges where people actually type: turning a loose description into the handful of parameters a layout needs, and putting the findings into a sentence. Both are checked: parsed numbers must appear in the text, and every number in the wording must appear in the computed facts. When the model is down or rate-limited the same page works with the rule parser and a template sentence, and says so.

## Run locally

```bash
cd projects/sprinkler-hydraulic-design-checker
pip install -e ".[dev]"
uvicorn shdc.api:app --port 8080     # set LLM_GATEWAY_URL to enable the model option
pytest -q
python -m shdc.evals                  # exits 1 below the gate
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page with an SVG plan view, no database. One container, 192 MB, `GET /health`, `$PORT`.
- **Hydraulics (`hydraulics.py`):** tree networks only (loops and disconnected piping are rejected with a message). Hazen-Williams friction with C = 120 on schedule-40 inside diameters, equivalent lengths for elbows and tees, 0.433 psi per foot of rise, heads as `Q = K sqrt(P)` with K 5.6. The remote area is the hydraulically farthest heads until the hazard class's design area is covered; the solver finds the lowest riser pressure at which every head in it meets the density flow (and 7 psi) by bracketing and bisection around a damped fixed-point flow solve. Supply is a two-point water test curve `P = Ps - (Ps - Pr)(Q/Qt)^1.85`, with a hose allowance added to the demand.
- **Checks:** supply margin (warn under 5 psi), velocity at most 20 ft/s, no node above 175 psi, coverage per head within the class limit. The hazard densities, areas and limits in `model.py` are illustrative.
- **Layout from words (`parse.py`):** regex rules over a normalised sentence (number words, fractional inches) fill ten parameters; `generate.py` builds the layout from them. With the model switched on, the gateway is asked for JSON; a value is accepted only if its number appears in the text, and a conflict with the rules is resolved for the rules.
- **DXF (`dxf.py`):** ASCII DXF with `PIPE-<size>` lines, `HEAD-K<k>` circles, a `SOURCE` point and `FIT-ELBOW/TEE` points; endpoints are joined by coordinate. Export then import reproduces the same result.
- **Fix search (`review.py`):** greedy: upsize the fastest pipe over the limit, else the pipe with the largest friction loss, recalculating each step, at most 12 steps. A coverage failure is reported as not fixable by pipe size. The wording step sends the computed facts (max 110 tokens) and rejects any reply containing a number not in them.
- **Model access:** `llm.py` calls the shared gateway (`LLM_GATEWAY_URL`); `x_tier` and `x_label` are shown, an offline-tier reply counts as unavailable.
- **Eval and tests:** `python -m shdc.evals` runs offline: parser accuracy per field on 8 descriptions (gate 0.95), expected failures and fixability on 5 layouts, flow balance / minimum head flow / friction-plus-elevation invariants on 16 generated layouts, and the DXF round trip. Tests also cover a hand-computed single-head case, monotonic pipe sizing, loop rejection, the model accept/reject paths and the API. The descriptions are written by the same author as the parser, so the parser numbers show regression protection, not accuracy on unseen text.
