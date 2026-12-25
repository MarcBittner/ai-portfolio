# Dependency-Risk Rollout Kit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://supply-chain-policy-rollout-kit.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A security team that turns on a package scanner can get more alerts than it can read.
This app shows the work of fitting one to a customer: scan their repositories, cut the noise,
write their own rule, send alerts to their channel and hand over a playbook.

**Live demo: [supply-chain-policy-rollout-kit.demo.tanglement.ai](https://supply-chain-policy-rollout-kit.demo.tanglement.ai)**

The customer, the repositories, the advisories and the facts about each package are invented.

![A scan of a sample repository with blocked, warned and clean packages](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supply-chain-policy-rollout-kit/docs/main.webp)

## Try it

1. Press **Scan**. Each package of the chosen repository gets a verdict: block, warn or ok. Press **Why?** beside a flagged one for a short explanation and a label saying who wrote it.
2. Press **Tune alerts**. A table compares every alert with what is left after tuning, with precision and recall. It names what was missed and what was raised without need.
3. Press **Draft rule** for the request about copyleft licenses, then **Dry-run on all repos**. You see the new alert it would raise and the scores before and after.
4. Press **Try approving as the engineer** and read the refusal. Then press **Apply as approver**.
5. Press **Send first page-level alert**, then **Send it again** and **Send with a tampered body**. The message is delivered once, the repeat is marked a duplicate and the tampered one is rejected.

**Generate playbook** writes the handover document.

## What it does

| Part | What it does |
|---|---|
| Scan | Reads a sample or a pasted manifest (package.json, or simple requirements lines) and checks known packages against the rules |
| Tune | Sends each alert to page, ticket, digest or suppressed |
| Custom rule | Turns a sentence into a rule, validates it, shows its effect and asks for an approver |
| Alert delivery | Signs a webhook, checks the signature and the delivery id, and lists the channel messages |
| Playbook | Writes a handover document from the sample repositories, rules and results |

## How the AI is kept honest

- **Code decides the verdicts.** Rules in `scan.py` mark each package. The model drafts a rule from a sentence, explains a finding or writes the playbook's opening summary. A drafted rule takes effect only after a person applies it.
- **A drafted rule must fit a fixed shape.** It needs an id, block or warn, and conditions built from listed fields and operators. A valid rule can still mean something other than the sentence, so read the dry run.
- **Explanations get a narrow check.** A reply with a web address that starts with http or www, or with a digit figure not found in the package facts, gives way to a template. The reply is trimmed before this check, and words are not checked, so an explanation can still state something false.
- **The score can show a miss.** Results are compared with a hand-written list of packages that needed a person. With the built-in rules, one such package gets no page or ticket.

![Scores before and after a customer rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supply-chain-policy-rollout-kit/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Scanner and rules]
  S --> T[Alert tuner]
  T --> H[Signed webhook and receiver]
  T --> P[Playbook]
  A -. draft, explain, summarise .-> G[Model gateway, optional]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or newer |
| Web | FastAPI, Uvicorn, one HTML page |
| Validation | Pydantic for request bodies on the page, hand-written checks for rules |
| Model | A chat-completions gateway set by `LLM_GATEWAY_URL` |
| Storage | In the server process, no database |

## Run it

You need Python 3.11 or newer.

```bash
cd projects/supply-chain-policy-rollout-kit
./run.sh setup
./run.sh test
./run.sh serve
```

Then open http://127.0.0.1:8072. Without `LLM_GATEWAY_URL`, explanations and the summary come from templates, and a keyword matcher drafts the sample rules.

## Technical details

**Data.** Repositories, packages and advisories are written into `data.py`, with a fixed as-of date. A pasted manifest is scored only for package names in that list.

**Privacy.** With a gateway set, the app sends it text built from your sentence or from the findings, including rule names you typed, and the visitor's address as a header. Do not paste anything private.

**Approval.** The app has no sign-in. It checks that the approver is one of the two listed customer roles and differs from the author named in the request. It does not prove who is asking.

**Webhook.** The receiver checks an HMAC-SHA256 signature over the raw body, using a demo secret that the page shows. The channel is a list in memory, not a real chat service.

**State.** The server holds your rules and channel under an id stored by the browser tab, and drops old ones when many visitors use it. **download .md** is a plain link that does not send that id, so a rule you applied on the page is not in it.

**Limits.** A pasted manifest of more than 20,000 characters is refused, and so is a sixth customer rule.

**Tests.** The tests in `tests/` cover parsing, verdicts, rule validation, tuning scores, the approval check, webhook replay and tampering, and replies from a stand-in gateway.

**Not included.** No real advisory feed, no live dependency resolution, no accounts and no database.
