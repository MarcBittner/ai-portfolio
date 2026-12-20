# devtool-growth-plan-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A working demo of the first month of growth work for a developer-security product that has a website, positioning and playbooks but few paying accounts. It reads six months of channel data, judges each channel, writes a four-week plan and shows what moving effort between channels would do. A model then drafts the summary for the founders.

**Live:** https://devtool-growth-plan-desk.demo.tanglement.ai

All data is synthetic: seven channels over six months, from visit to trial, connected repository, qualified and won account.

## Try this (about 3 minutes)

1. Press **Load six months of channel data**. The table is sorted by cost per account. Marketplace listings and community content win accounts for a fraction of what paid search costs; paid social wins none.
2. Read the **weakest step** column. For most channels it is visit to trial; for webinars it is trial to connected repository.
3. Press **Build the plan**. Week 1 fixes tracking and talks to customers, week 2 pauses the channels marked *cut*, week 3 backs the ones marked *scale*, week 4 sets a monthly pipeline review.
4. Move the slider. It shows the accounts lost from the cut channels against the accounts gained from the hours moved to the scale channels, at a quarter of their current yield per hour.
5. Press **Draft summary**. The shared model gateway writes three sentences from the data. The page shows which model tier answered; a small fallback model is labelled as one.

## Why it is built this way

- **Code judges, a model phrases.** Cost per account, the weakest step, the verdict and the plan are deterministic. The model only writes the summary, and its answer is discarded if it does not use the data.
- **Cost includes hours.** A free channel still costs the time spent on it, so hours are priced at $60.
- **Weakest step against the best other channel.** A rate is only low relative to what the funnel can do elsewhere.
- **Gains are discounted.** Extra hours on a channel do not earn what the first hours did.

## Run it

```bash
pip install -e ".[dev]"
uvicorn growth_plan.api:app --port 8080
growth-plan        # prints the verdicts and the plan
pytest -q
```

## Technical details

- Python 3.11, FastAPI, no database; the data is generated from a fixed seed at start.
- `data.py`: seeded generator, per-channel stage rates. `analysis.py`: totals, cost per account, payback against a $6,000 yearly contract, verdicts (scale at 80% of the median cost or less, cut at 160% or more or spend with no wins), plan, scenario. `llm.py`: gateway client with tier label and a topic check.
- Container: non-root, `$PORT`, `GET /health`, 256 MB.
