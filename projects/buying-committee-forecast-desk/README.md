# buying-committee-forecast-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://buying-committee-forecast-desk-demo.tanglement.dev

![open deals screen](docs/screenshot.png)

A sales team selling an AI platform often has one keen engineer and a forecast that says the deal is nearly closed. This desk checks each deal against what actually happened with the four groups who decide: AI engineering, AI operations, the data platform team and an executive sponsor. It shows which deals are ahead of their evidence, whom to contact next and what to say. All companies, people and activity are invented.

## Try it

1. Press **Reset sample data**. The headline reads "Reps call $730K commit. The evidence supports $0."
2. Press **Northwind Freight**. The rep says Commit, the evidence says Technical validation. **Threads to open next** has draft notes, each quoting a dated public signal.
3. Under **Log an activity**, set **Person** to *Marco Ruiz (Chief AI Officer)* and **What it shows** to *Budget owner confirmed*, then press **Add activity**. The deal moves to Business case.
4. Add *Dan Okafor* with *Security review passed*, then *Marco Ruiz* with *Signature process known*. The deal reaches Commit and the headline changes to $310K.
5. Press **New logos**. Accounts with no contact yet are ranked by their recent public signals, with an opening note for the first one to approach.

## Why it is built this way

- **The stage comes from evidence, not from a dropdown.** Each stage has written exit criteria and a deal cannot skip one. A rep can see exactly what is missing.
- **Contact older than 30 days counts as stale.** A champion who went quiet should not hold a deal in commit.
- **No signal, no draft.** Outreach is only written when there is something real and dated to quote, so a note never invents a reason to get in touch.
- **Governance questions follow the facts about each AI system.** A missing test set, decision log or owner raises the matching question, worded once for an engineer and once for a Chief AI Officer.

## Technical details

Python and FastAPI with a plain HTML and JavaScript page. The rules are in `src/committee_desk/engine.py` and the invented records in `src/committee_desk/data.py`. Activity you add stays in your browser and is sent with each request, so the server holds no state and visitors never see each other's changes.

Tests cover the stage rules, stale contact, the drafts quoting only listed signals, the governance questions, the prospect ranking and refused input.

Not included: a CRM connection, a language model, sign-in and saving. Drafts are filled from templates and nothing is sent.

```sh
pip install -e ".[dev]" && uvicorn committee_desk.app:app --port 8080
```
