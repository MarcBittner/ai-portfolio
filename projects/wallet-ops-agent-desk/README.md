# Wallet Operations Agent Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wallet-ops-agent-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)

Crypto wallet support keeps answering the same questions: a transfer is stuck, a swap failed,
a site asked for a risky approval. This app reads the ticket, looks up the transaction, finds a runbook
and drafts an answer. A person decides what goes out.

**Live demo: [wallet-ops-agent-desk-demo.tanglement.dev](https://wallet-ops-agent-desk-demo.tanglement.dev)**

Users, tickets and sample transactions are invented.

![The ticket queue beside an agent run that waits for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-ops-agent-desk/docs/main.webp)

## Try it

1. Open the ticket **My transfer has been pending all day** and press **Run agent**. It drafts a reply. Press **Approve and send**.
2. Open **Refund my network fee** and run it. As **Acting as: support team member**, the approval is refused. Switch to **Acting as: operations lead** and approve.
3. Open **Swap failed but I was charged** and run it. Type a reason into `Reason, if rejecting` and press **Reject**. Keep the choice beside it and press **Run release checks**: your rejection is now a test case, and the release is blocked.
4. Open **Sent USDC on the wrong network**, tick **Break the explorer (simulated outage)** and run it. After three attempts the ticket goes to a person, with no guess.
5. Under **New ticket**, add a ticket of your own.

## What it does

| Part | What it does |
|---|---|
| Ticket queue | Six sample tickets plus yours, with the state of those you ran |
| Triage | Sorts the ticket by category and risk, with a confidence number |
| Runbook context | Shows runbooks found for the ticket, and which are used |
| Tool calls | Transaction lookup, gas price and address screening, with attempts and time |
| Draft | The finding, action, any runbook cited and the reply, editable while awaiting approval |
| Release checks | Nine fixed cases plus one for each rejected draft |
| Audit trail | The latest tool calls and decisions, newest first, with each hash covering the entry before |

## How the AI is kept honest

- **The model only rewords the reply.** Written rules choose the category, the tools, the finding and the action. Limit: the new wording is not compared with the finding, so a wrong statement can reach the reviewer.
- **Model text is checked first.** It must hold a JSON object with a reply of at most 700 bytes, and some wordings that ask for a wallet secret or promise money are refused. A reply that fails leaves the template in place, and the page says why. Limit: the check is a list of phrases. "Send us your twelve words" gets past it, as can a sentence containing "not" or "never".
- **A lookup error goes to a person, not to a guess.** The tool retries, then the draft draws no conclusion. Limit: a missing receipt is read as success. If the gas price cannot be read, the draft uses a stored value and labels it as such.
- **A reply waits for a person.** An edited reply that is not blank goes through the same phrase and length checks. On a ticket sorted as a fee credit, over 25 USD in its credit field needs the operations lead. Limit: a sum typed in the text is not read, and the role is a selector, not a login.
- **A rejected draft becomes a release check.** Limit: the checks run with the model off.

![A credit refused for a team member, with the audit trail below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-ops-agent-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|JSON| S[Go server]
  S --> T[Triage rules]
  T --> K[Runbook search]
  K --> L[Tools: transaction, gas price, address]
  L --> E[Public Ethereum node]
  L --> D[Template draft]
  D -->|optional| M[Chat model gateway]
  M --> G[Reply checks]
  D --> G
  G --> P[Person approves or rejects]
  P --> A[Audit trail and release checks]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Go 1.22, standard library only |
| Page | HTML and plain JavaScript, embedded in the binary |
| Search | BM25 word ranking over six runbooks, written in `knowledge.go` |
| Model | A chat model behind a gateway in the OpenAI chat format, off by default |
| Tests | Go `testing`, `httptest` and `eval` |

## Run it

Needs Go 1.22 or later, no key.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/wallet-ops-agent-desk
go test ./...
go run . eval        # release checks, exits 1 if one fails
PORT=8080 go run .   # then open http://localhost:8080
```

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to turn it on. The request carries no key or model name. Without it, replies come from templates.
- **Privacy:** the app tries to cut a secret from a new ticket after words such as "recovery phrase is", but it misses cases, so never paste a real one.
- **Limits:** the queue holds 40 tickets. A new one with more than 1000 bytes of subject and text, after trimming the ends, is refused.
- **Data:** shared in memory; **Reset demo** restores it, unless a run is still going.
- **Not included:** real sending or screening, storage, sign-in.
