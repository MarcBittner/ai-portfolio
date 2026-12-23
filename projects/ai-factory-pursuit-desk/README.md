# ai-factory-pursuit-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-factory-pursuit-desk-demo.tanglement.dev

![pursuit desk with six accounts and one opened](docs/screenshot.png)

A seller of factory-built AI compute works a few very large accounts: owners of wind power, colocation halls, GPU clouds and data center sites. The desk shows how soon each one could be running compute on power it already holds, what an earlier start is worth, and whether the sales forecast is backed by what the buyer has actually said. All data is invented.

## Try it

1. Press **Reset sample data**. Commit called by the seller reads $2,179M, but the evidence supports only $998M.
2. Click **Cierzo Wind Holdings**. You see first compute in 7 months against 30 for a campus build, and a warning that its **Commit** call is only **Best case**.
3. Under **Qualification**, choose **Decision process**, type `Board vote set for March 12` and press **Record evidence**. Do the same for **Paper process** with `Counsel sent redlines`. The account moves to **Commit** and the totals rise.
4. In **Deal structure**, set **Modules** to 6 and **Discount %** to 14, then press **Update terms**. The site cannot hold six, and the discount now needs the chief executive.
5. Set **Modules** back to 3 and press **Update terms**. Pick a **Reader** and press **Draft brief with AI**. Below the draft you see who wrote it and what was checked. Nothing is sent.

## Why it is built this way

- The forecast category is worked out from the eight MEDDPICC qualification points, so a hopeful call shows up as a gap.
- Power comes first. A site with power more than 12 months away cannot reach Commit.
- A language model writes the brief and code checks it. A draft with a figure that is not on the deal sheet, a wrong number of months saved, or a claim that something is already built is replaced by a standard brief. The check is narrow, so read a draft before using it.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API), with a plain HTML, CSS and JavaScript page.
- Sizing, forecast and discount approval are pure functions in `src/pursuitdesk/rules.py`.
- Data is held in memory, shared by all visitors and reset on restart.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the standard brief is used.
- Tests cover sizing, forecast rules, approval limits, the draft checks and the API.
- Not included: sign-in, a CRM connection, a database. Planning prices and build times are made-up round figures.

```sh
docker build -t ai-factory-pursuit-desk . && docker run -p 8080:8080 ai-factory-pursuit-desk
```
