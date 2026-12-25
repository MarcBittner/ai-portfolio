# Inbox Action Agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://inbox-action-agent.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A team's mail turns into follow-up work: a CRM entry, a bug ticket, a reply. This app reads a mail, proposes those steps, and waits for you to
approve them.

**Live demo: [inbox-action-agent.demo.tanglement.ai](https://inbox-action-agent.demo.tanglement.ai)**

The mails and people are invented; tools only write rows.

![A triaged mail with its draft reply and proposed steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inbox-action-agent/docs/main.webp)

## Try it

1. Open **Pricing for a 12-seat team** and press **Triage**. You see the intent, a draft, its source and the proposed steps.
2. Press **Approve and run**. The **Tool state** column fills with a CRM contact, a Slack note and the saved draft.
3. Open **Export fails with a 500 on a large mailbox**, press **Triage**, then **Approve, crash mid-run**. The run stops after the first step was written but before it was recorded. Press **Resume run**: the page reports one duplicate suppressed.
4. Open **Action required: updated remittance details** and press **Triage**. The requests in the body to forward and reply show as blocked. After you approve, the mail is quarantined and #security is told.
5. Scroll to the eval table for scores per intent. **Reset session** clears your runs.

## What it does

| Part | What it does |
|---|---|
| Inbox | Lists the demo mails |
| Triage | Picks an intent by keyword rules. Sales, bug, scheduling and support mails get a reply draft |
| Proposed steps | Shows each tool call, and the reason when one is blocked |
| Tool state | Shows what the approved runs wrote |
| Eval | Scores the intent rules on the labelled mails |

## How the AI is kept honest

- **Code picks the intent; the model only words the reply.** The intent comes from keyword counts, with a bonus for GitHub senders on developer notices, and injection phrases override them. Limit: the sender chooses the words, so a sender can steer which playbook is proposed.
- **Some links and prices get a model draft replaced.** Pattern checks catch links starting http or www, ordinary email addresses, "[", "subject:" and amounts written like $500 or 500 USD. An empty draft or one over 600 bytes is swapped too. The page says why. Limit: a bare domain or "500 dollars" passes.
- **Some requests in a mail body become blocked steps.** Body text with forward, send, delete or reply with can become a blocked step, when the body matches the injection pattern or that piece of text holds a lowercase email address. Limit: other wordings and some punctuation give no blocked step. Body text can still travel inside a playbook step, such as a bug ticket.
- **A resumed run writes each step once.** Each step has a key made of run and step number, and the database refuses a second row for it. Limit: approving the same mail again starts a new run and writes the steps again.

![A mail with embedded instructions: two steps blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/inbox-action-agent/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser with HTMX] --> H[Go HTTP handlers]
  H --> C[Keyword classifier and planner]
  H -->|reply draft| G[Model gateway, optional]
  C --> Q[Gate on each step]
  H -->|on approve| F[Run executor]
  F --> D[(SQLite in memory: runs, steps, effects)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library HTTP and HTML templates |
| Page | HTML rendered on the server, with HTMX |
| Data | SQLite in memory through `modernc.org/sqlite` |
| Model | A gateway answering `/v1/chat/completions` without a key; template drafts without one |
| Tests | Go tests and an eval command |

## Run it

Needs Go 1.22 or later.

```bash
cd projects/inbox-action-agent
./run.sh test
./run.sh eval     # prints the eval table, exits 1 below the thresholds
./run.sh          # serves on port 8080 unless PORT is set
```

Set `LLM_GATEWAY_URL` to get model-written drafts; without it, drafts are labelled templates.

## Technical details

- **Visitors:** each browser gets a `sid` cookie, and runs and tool state are kept per cookie. A check every ten minutes drops visitors whose newest run is over an hour old.
- **What leaves the app:** with a gateway set, Triage on a sales, bug, scheduling or support mail sends the sender's first name, the subject and the body, plus a visitor id taken from the forwarded-for header or the network address.
- **Gate:** a step must use a listed tool. Slack posts go to #sales, #eng, #finance or #security, and a saved draft goes to the mail's sender.
- **Edited drafts:** the server checks a non-empty edited draft again and refuses a failing one with status 400; the page does not show that message. An emptied box, or a form too large to read, saves an empty draft.
- **Model failures:** with a well-formed gateway address, a failed request, a rate limit or an unreadable reply gives the template draft.
- **Data:** 8 mails shown and 11 held out, written together with the rules, so the eval catches regressions and is not a benchmark. It fails below 85% accuracy, below 80% on held-out mails, or if a suspicious mail gets no blocked step.
- **Tests:** they crash four mails' runs at each step that is not blocked and compare which tools ran with an uninterrupted run.
- **Not included:** real accounts or sign-in.
