# wallet-ops-agent-desk

[![projects-ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
![Go](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)

![The ticket queue beside an agent run waiting for approval](docs/screenshot.png)

Support and operations teams at a crypto wallet answer the same questions all day: a transfer is stuck, a swap failed, funds went to the wrong network, a site asked for a token approval. This internal tool does the reading and checking for them, drafts the answer, and leaves the decision to a person.

**Live:** https://wallet-ops-agent-desk-demo.tanglement.dev (sleeps when idle, so the first load can take a minute). Users, tickets and transaction records are invented.

## Try this (about three minutes)

1. **Pending all day.** Run the agent. It compares the transaction's fee with the live Ethereum gas price and drafts a reply. Approve it.
2. **Refund my network fee.** Try to approve as a team member: refused. Switch to operations lead.
3. **Swap failed.** Reject the draft and give a reason. Run the release checks: your rejection is now a test case, and the release is blocked.
4. **Break the explorer.** The lookup retries three times, then the ticket goes to a person with no guess about the transaction.
5. **New ticket.** Paste a real Ethereum transaction hash and it is read from a public node.

## What it does

| Step | How |
|---|---|
| Triage | Structured result: category, risk, confidence |
| Knowledge retrieval | BM25 over six runbooks, packed into a fixed context budget; you see what was left out |
| Tool calling | Transaction lookup, live gas price, address screening; per-call timeout and retries |
| Structured output | The model must answer with `{"reply": "..."}`; anything else is dropped for the template |
| State | new, awaiting approval or escalated, then sent or rejected; a decided ticket cannot be rerun |
| Human approval | Nothing is sent without a person; a credit over 25 USD needs the operations lead; edits are checked too |
| Audit | Append-only, hash-chained record of tool calls and decisions |
| Evaluation | Golden cases run in CI and in the page; rejections add cases |

## Limits

- Triage and tool choice are rules, not a model. A model only rewrites the reply text, through any OpenAI-compatible endpoint (`LLM_GATEWAY_URL`); without one the template is sent to review.
- Sending replies, the address screening list and the sample transaction index are simulated.
- State is in memory and shared by all visitors; Reset restores it. The reviewer role is a selector, not a login.

## Run it

```sh
go run .          # http://localhost:8080
go test ./...
go run . eval     # release gate, exit 1 on failure
```

## Technical details

Go 1.22, standard library only, static HTML and JavaScript embedded in the binary. `ETH_RPC_URL` overrides the Ethereum node. `agent.go` is the workflow, `tools.go` the integrations, `knowledge.go` retrieval, `llm.go` the model contract, `evals.go` the release gate, `server.go` the API and approval rules.
