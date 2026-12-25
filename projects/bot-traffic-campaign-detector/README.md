# Bot traffic campaign detector

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://bot-traffic-campaign-detector.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

A model-hosting platform can be gamed by fake accounts, inflated downloads and scrapers. This app finds groups of such accounts in one day of traffic, proposes what to do
about them, and measures what still works after the attackers adapt.

**Live demo: [bot-traffic-campaign-detector.demo.tanglement.ai](https://bot-traffic-campaign-detector.demo.tanglement.ai)**

All accounts, addresses and repos are invented. Enforcement is simulated.

![Flagged cases and the evidence behind the fake-account wave](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bot-traffic-campaign-detector/docs/main.webp)

## Try it

1. Press **Run pipeline**. For campaign 1 you see 523 accounts, 95 scored as unusual, 15 exempt and 108 flagged.
2. Click case C1, then press **Write analyst note**. You get a note from a code template, and the model's version when a model answers.
3. Press **Propose action**. Read the scope, then press **Approve (simulated)**. The tab **Monitor and audit** records it.
4. Back on **Investigate**, pick **campaign 2: attackers adapted** and press **Run pipeline**. Now 114 accounts are flagged, six of them legitimate.
5. Open **Signals under attack**. The two blocklists built from campaign 1 catch no abusive account in campaign 2.

## Screens

| Screen | What it does |
|---|---|
| Investigate | Runs a campaign, lists cases with evidence and a link graph, takes confirm and reject, and proposes actions on cases that are neither exempt nor rejected |
| Signals under attack | Scores each signal on its own, on both campaigns |
| Eval | Results per class against the generator's labels, with a pass or fail gate |
| Monitor and audit | Review counts and a log of the latest proposals and decisions |
| Pipeline SQL | The queries that build the account features |

## How the AI is kept honest

- **The model writes the note; code decides who is flagged.** Verdicts and scopes come from rules and a small classifier. The limit: the language model's text is shown even when a check on it fails, with a note of what failed.
- **Cited ids and numbers are checked.** A cited `[acct:ID]` from outside the case is replaced, and digit runs not found in the facts are listed. The limit: 1, 2 and 3 are skipped, digits inside an `[acct:ID]` tag or inside the example ids are not listed, an id in another form and a number in words are not checked, and a real number used wrongly passes.
- **Exemptions rest on what an account is.** A registered account with token sign-in is exempt, and so is a crawler whose requests nearly all carry its name and come from a verified range. The limit: an exempt account is not flagged whatever it does.
- **Weaker evidence gets a challenge.** The hard action needs two kinds of link or a high anomaly score. The limit: every member of the scraper group gets the hard action.
- **Labels stay out of the rules.** The links and thresholds do not read the generator's labels. The limit: the classifier is trained on the labels of a third of campaign 1, so its campaign 1 scores are not independent of them.

![Each signal compared before and after the attackers adapt](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/bot-traffic-campaign-detector/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  G[Traffic generator] --> Q[(SQLite features)]
  Q --> D[Links, scores, classifier]
  D --> C[Cases]
  C --> N[Note from template and model]
  C --> P[Proposal, guard, approval]
  P --> L[(Audit in memory)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python, FastAPI, Uvicorn, Pydantic |
| Features | SQLite with window functions, from the standard library |
| Detection | Scores from the median, union-find over account links, a logistic regression written in Python |
| Model | Optional, behind a chat completions gateway |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/bot-traffic-campaign-detector
pip install -e ".[dev]"
pytest -q
uvicorn botdetect.api:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` before the last line to get model notes.

## Technical details

- **Data:** a seeded generator builds two campaigns. Each has humans, CI jobs, research crawlers and three abusive operations. In campaign 2 the operators adapt, with separate devices and staggered signups, and still push the same kinds of target.
- **Links:** shared device, five or more signups from one mail domain in the same ten-minute window, rare targets in common, and groups of 5 to 120 accounts repeating downloads of one repo.
- **Measured here:** campaign 1 flags all 108 abusive accounts and no legitimate one. Campaign 2 flags all 108 and 6 legitimate ones. The data is made to be separable, so this is not accuracy on real traffic.
- **Guard:** approval of more than 100 accounts is refused as needing a second approver. There is no second approver step, and no case in this data is that large.
- **Privacy:** with a gateway set, the note request sends the first `x-forwarded-for` address, or the connection's when there is no such header, in an `x-visitor-id` header.
- **State:** reviews, proposals and the audit log live in memory, are shared by all visitors and are lost on restart. A rejected case leaves the count for everyone. There is no sign-in.
- **Model:** the app posts to `/v1/chat/completions` with no key and no model name, so the gateway must supply both. A gateway reply whose content is null makes the note request fail.
