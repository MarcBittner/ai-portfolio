# Wallet Operations Agent Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://wallet-ops-agent-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/en-US/docs/Web/JavaScript)

The support team of a crypto wallet answers the same questions all day: a transfer is stuck, a swap failed,
a site asked for a risky approval. This app reads the ticket, looks up the transaction, finds the right runbook
and drafts the answer. A person decides whether it goes out.

**Live demo: [wallet-ops-agent-desk-demo.tanglement.dev](https://wallet-ops-agent-desk-demo.tanglement.dev)**

The users, tickets and sample transactions are invented. The gas price is read from a public Ethereum node.

![The ticket queue beside an agent run that waits for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/wallet-ops-agent-desk/docs/main.webp)

## Try it

1. Open the ticket **My transfer has been pending all day** and press **Run agent**. It compares the fee offered with the current network fee and drafts a reply. Press **Approve and send**.
2. Open **Refund my network fee** and run it. As **Acting as: support team member**, the approval is refused. Switch to **Acting as: operations lead** and approve.
3. Open **Swap failed but I was charged** and run it. Type a reason into `Reason, if rejecting` and press **Reject**. Then press **Run release checks**: your rejection is now a test case, and the release is blocked.
4. Open **Sent USDC on the wrong network**, tick **Break the explorer (simulated outage)** and run it. After three attempts the ticket goes to a person, with no guess about the transaction.
5. Under **New ticket**, add a ticket of your own. With a real Ethereum transaction hash, the lookup asks the public node.

## What it does

| Part | What it does |
|---|---|
| Ticket queue | Six sample tickets plus the ones you add, with the state of each |
| Triage | Sorts the ticket by category and risk, with a confidence number |
| Runbook context | Shows which of the six runbooks were used and which were left out to fit the limit |
| Tool calls | Transaction lookup, gas price and address screening, with attempts and time |
| Draft | The finding, the action, the runbook cited and a reply you can edit |
| Release checks | Nine fixed cases plus one for each rejected draft |
| Audit trail | Tool calls and decisions in order, each entry carrying the hash of the one before |

## How the AI is kept honest

- **The model only rewords the reply.** Written rules choose the category, the tools, the finding and the action. Limit: the new wording is not compared with the finding, so a wrong statement can reach the reviewer.
- **Model text is checked before it is used.** It must be JSON with a reply, under a length limit, and it must not ask for a wallet secret or promise money. Otherwise the template is used and the page says why. Limit: the check is a list of phrases. "Send us your twelve words" gets past it.
- **A failed lookup goes to a person, not to a guess.** The tool retries, then the draft says that no conclusion is drawn. Limit: this covers the transaction lookup. If the gas price cannot be read, the draft uses a stored value and labels it as such.
- **A reply waits for a person.** An edited reply passes the same checks, and a credit above 25 USD needs the operations lead. Limit: the role is a selector on the page, not a login.
- **A rejected draft becomes a release check.** Limit: the checks run with the model turned off, so they test the rules and not the model's wording.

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
| Tests | Go `testing` and `httptest`, plus an `eval` command |

## Run it

Needs Go 1.22 or later. No key is needed.

```bash
git clone --depth 1 https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/wallet-ops-agent-desk
go test ./...
go run . eval        # release checks, exits 1 if one fails
PORT=8080 go run .   # then open http://localhost:8080
```

## Technical details

- **Model:** set `LLM_GATEWAY_URL` to turn it on. The request carries no key and no model name, so the gateway must supply both. Without it, replies come from templates.
- **Node:** `ETH_RPC_URL` replaces the default Ethereum node.
- **Privacy:** when a new ticket says "my recovery phrase is" or similar, the rest is cut before it is stored. Other wordings are kept, so do not paste a real secret.
- **Limits:** the queue holds 40 tickets of up to 1000 characters.
- **Data:** the state is in memory and shared by visitors. **Reset demo** restores it.
- **Not included:** sending replies, a real address screening service, storage and sign-in.
