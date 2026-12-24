# Consent Agent Gateway Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://consent-agent-gateway-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A consent banner sets what a website may track. If an AI agent can edit it, one wrong call can
switch off a legal opt-out for many visitors. This app puts checks between the agents and the
banner settings, and shows why each call was allowed or refused.

**Live demo: [consent-agent-gateway-desk-demo.tanglement.ai](https://consent-agent-gateway-desk-demo.tanglement.ai)**

All tenants, visitors and records are invented.

![An agent's publish call stopped by the policy gate](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consent-agent-gateway-desk/docs/main.webp)

## Try it

1. Open **Audit** and press **Reset the demo data**. Then open **2. Ask an agent** and leave the release agent selected.
2. Click the sample **Turn off GPC for California and publish it**, then press **Plan and run**. The change is saved as a draft. The publish call is stopped, because a visitor who sends the opt-out signal would still be tracked.
3. Click the sample **Export the records for sub_1042**, then choose **External assistant (Claude, read only)** and press **Plan and run**. Choose after the click, which resets the agent. The export is denied, and nothing runs. The support agent can export, but sees a masked email address.
4. Click the sample **Delete subject sub_1042**, then choose the privacy agent and press **Plan and run**. It is denied until you tick the box for human approval and run it again.
5. Open **4. Claude Code guardrails** and press **Scan**. The sample text holds a key and a card number, so the verdict is block.

## What it does

| Tab | What it is for |
|---|---|
| Agent tools | Seven tools with the permission each needs, and five agents |
| Ask an agent | Turns a sentence into tool calls and shows each check |
| Versions and rollback | Published settings, the draft, and what a visitor would get |
| Claude Code guardrails | Sample team files, and a scan for some keys, card numbers and emails |
| Eval | Eight access decisions and ten scan inputs, with the two known misses |
| Audit | Recent tool calls, allowed or denied |

## How the AI is kept honest

- **The model proposes and code decides.** Each call passes the same five checks: tool, permission, tenant, human approval and rate limit. A test model that planned a delete for the read-only agent was refused. A bad plan within an agent's permissions still runs.
- **A plan with an unknown tool is dropped whole.** So is one with a badly formed draft value or visitor id. Keyword rules take over, and the page says so. A wrong reading of your request is not caught. Nor is a draft for a made-up region: that step fails, and later steps still run.
- **The publish gate tests the opt-out signal in each region.** A draft that ignores the signal is refused. So are an empty banner text and an unknown mode, which the drafting tool already turns down. The choice of mode is not judged: a change of the EU from opt-in to notice is published.
- **A delete needs human approval.** Over `POST /mcp` an agent has no way to give it, even with an extra field in the call. On the web page it is only a box that a visitor ticks.
- **The scan stops some keys and some card numbers.** It gets 8 of 10 test inputs right. The one key format it knows is the AWS access key id. Other secrets need a form like `password=` and 10 characters, so `password: hunter2`, `DB_PASSWORD=` and a lone token get through. So does a card number written with dots.

![The scan with a key, an email and a card number](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/consent-agent-gateway-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> L[Planner: model or keyword rules]
  L --> E[Executor]
  X[Outside agent] -->|POST /mcp, token| E
  E --> Z[Five checks]
  E -->|publish| G[Publish gate]
  E --> D[(SQLite: versions, subjects, audit)]
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby 3.3, Rails 8.1, Puma |
| Page | Rails views with Turbo and Stimulus |
| Data | SQLite |
| Model | Used only when `LLM_GATEWAY_URL` names a gateway |
| Tests | Minitest |

## Run it

Needs Ruby 3.3 and Bundler. No key is needed.

```bash
cd projects/consent-agent-gateway-desk
bundle install
mkdir -p storage
bin/rails test
bin/rails db:prepare eval
bin/rails server
```

Then open http://localhost:3000.

## Technical details

- **Model:** the app posts to `v1/chat/completions` at the gateway address, with no key and no model name. Your request text and visitor address go with it.
- **Privacy:** visitors share the data and the audit log. The agent tokens are fixed demo values shown on the page. An email is masked unless the token may view personal data.
- **Versions:** a rollback adds a new version that copies the one before. A discarded draft is deleted, and a reset starts again at version 1.
- **Limits:** each agent gets 8 calls a minute, counted in the database.
- **Hook:** `bin/guard` is the same scan as a Claude Code hook. It blocks the keys and card numbers that the scan finds. An email alone only gets a note.
- **Endpoint:** `/mcp` is a small part of the protocol: `initialize`, `tools/list` and `tools/call`.
- **Not included:** sign-in, real approval tickets, and a banner on a real website.
