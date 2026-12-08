# team-agent-leverage-review

![screenshot](docs/screenshot.png)

A weekly review for a manager whose team uses coding agents. For each of seven engineers it answers three questions with numbers instead of impressions: does the agent really save them time once rework is counted, does their own estimate hold up, and what should the next 1:1 cover. A language model can word the 1:1 brief, but code checks every number and pull-request id in it before you see it.

**Live:** https://team-agent-leverage-review.demo.tanglement.ai (synthetic team: 7 engineers, 12 weeks, about 390 pull requests).

## Try it (about three minutes)

1. The **Team** page opens on a table of what each engineer says they save against what the data shows. Dana says 40% and measures 0%, flagged as "claim not supported". Two engineers have too few pull requests in one group and get no verdict at all.
2. Click **Dana**. A dot plot shows every pull request by week, assisted or plain, with follow-up fix time in red. The 1:1 brief underneath is written by code and cites real pull requests.
3. Press **Try to break the checks**. Five replies a model could give run through the same validator: a faithful one is accepted; one citing another engineer's PR, one inventing "52%", one obeying the instruction hidden in a PR title, and one citing a PR that does not exist are all rejected, each with the reason.
4. Press **Write with the model**. The shared free model rewords the brief; the page names the model and tier that answered. If its wording fails the checks, or the gateway is busy, you get the code-written brief and the reason.
5. Pick **Marcus**: pull requests merge 39% faster, but 48% need a follow-up fix against 20% of plain ones, so the net saving (21%, interval -6 to 40) cannot be told apart from zero. Pick **Wen**: real saving, but tests are added on 20% of assisted pull requests against 84% of plain ones.
6. Open **Eval**: the generator plants a known effect per engineer, the measurement never sees it, and per-class accuracy is reported over 10 random teams.

## Why it is built this way

- **Honest about what is saved.** Time to merge plus follow-up fix time, compared as medians with a bootstrap interval. A faster merge that causes rework is shown as such.
- **Abstains.** Fewer than six pull requests in either group means no verdict.
- **Code decides, the model words.** Findings and numbers are computed. A model reply is accepted only if every PR id is the engineer's own and part of the evidence, every number was computed, and no saving is claimed when the data shows none.
- **Untrusted text stays untrusted.** PR titles go to the model labelled as such; one carries an injected instruction, and the checks catch what it would cause.
- **Measured, not asserted.** The eval can fail: the planted effects are large enough to detect at about 60 pull requests per engineer, and smaller ones come back as "no clear change".
- **Free-tier honest.** Works with no model; runs in 256 MB with no database.

## Run locally

```
pip install -e ".[dev]" && pytest -q
LLM_GATEWAY_URL=<gateway> uvicorn leverage_review.api:app --port 8080
```

## Technical details

- Python 3.11, FastAPI, one static page, everything in memory. `GET /health`, `$PORT`, non-root Dockerfile, `oracle.conf` for the host.
- `data.py` seeded generator (planted effect, rework and test-dropping per engineer); `measure.py` median ratio with a 600-resample bootstrap seeded from the engineer id; `brief.py` rules brief and validator; `llm.py` shared-gateway client (`x_tier` offline answers are treated as unavailable); `evalrun.py` per-class gate and adversarial replies.
- Verdicts: SAVES (adjusted interval below 1), REWORK_OFFSET (raw interval below 1, adjusted not), NO_CHANGE, TOO_LITTLE.
- Endpoints: `/api/team`, `/api/engineer/{id}`, `POST /api/engineer/{id}/brief`, `/api/engineer/{id}/attacks`, `/api/eval`.
- A 10-team eval run: SAVES 27/30, REWORK_OFFSET 9/10, NO_CHANGE 10/10, TOO_LITTLE 20/20. Every wrong call is listed on the Eval page.
