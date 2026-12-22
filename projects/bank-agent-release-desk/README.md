# bank-agent-release-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bank-agent-release-desk-demo.tanglement.dev

![release desk blocking a proposed agent change](docs/screenshot.png)

A developer at a bank changes an AI agent that handles card disputes: a cheaper model, and a new tool that can credit money. This desk decides whether that change may be deployed, says exactly why not, and writes the Kubernetes files when it can. The bank, customers, cases, prices and error rates are all invented.

## Try it

1. Press **Run release checks**. You will see **Blocked: 4 checks failed**, each with the evidence and the fix.
2. Tick **Needs approval** beside `payments.issue_credit`, set **Model** to **Large model, private endpoint in the bank's account**, and press **Run release checks**. You will see **Released** with `deployment.yaml`, `networkpolicy.yaml` and `iam-policy.json`.
3. Under **3. Watch one run**, press **Show a wrong turn**. A customer's note tells the agent to pay out; the model asks to, and the runtime shows **Held for approval**.
4. Press **Try a real model** to run the same case on a small language model. Its answers vary from run to run; the permission rules do not.
5. Set **Agent** to **Wire limit requests** and press **Run release checks**. Every written rule passes, and it is still blocked: **Blocked: 2 checks failed** on test evidence alone.

## Why it is built this way

- Permissions and approvals are enforced in the runtime. A prompt can be argued with, a refused tool call cannot.
- One run proves little when the same input can give a different answer. Each case runs 100 times, the pass rate is read with its 95% range, and the change is compared with the version in production.
- The evaluations use a seeded stand-in for the model, so a release decision can be repeated and reviewed. The real model is kept for single runs you watch.
- Deployment files exist only for a change that passed, with a private image registry, default-deny network rules and a role that can read only that agent's secrets.

## Technical details

- Python 3.11, FastAPI, Pydantic. REST API at `/docs`; the web page is plain HTML and JavaScript.
- The bank's tools are an MCP server (official Python SDK, streamable HTTP at `/mcp/`), and the agent runtime calls them through it.
- `python -m releasedesk.cli agent.json --out k8s` runs the same checks in a pipeline and exits 1 when blocked. `agent.json` is the body of `POST /api/release`.
- `LLM_GATEWAY_URL` points the real-model button at an OpenAI-compatible endpoint. Without it that button says no gateway is configured.
- Tests (pytest) cover the statistics, each blocking rule, the runtime holds and refusals, the MCP endpoint, the audit chain and the command line.
- Not included: sign-in, applying files to a cluster, a real payment or customer system, durable storage. The audit record resets on restart. Token and latency figures are estimates.

```sh
docker build -t bank-agent-release-desk . && docker run -p 8080:8080 bank-agent-release-desk
```
