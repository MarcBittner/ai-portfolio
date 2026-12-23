# studio-agent-tool-gateway

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://studio-agent-tool-gateway-demo.tanglement.dev

![An agent reads the failing render service, then its rollback waits for a person](docs/screenshot.png)

An animation studio's platform team wants AI agents to help run the render farm, without letting an agent break it. Here an agent looks into a failing AI denoise service before the morning's dailies (the daily review of new shots). It can read what it needs, but a change to production waits for a person, and every call is written down. The studio, clusters and shows are invented.

## Try it

1. Press **Reset studio**. The banner reads **Dailies at 9:00 are blocked**.
2. Press **Run triage agent**. It reads health, logs and the runbook, then asks to roll back. The logs show a removed secret and a flagged instruction planted in a shot note. The rollback is marked **held**.
3. Under **Waiting for a person**, press **Approve**. The banner turns to **Farm healthy**.
4. Press **Run hijacked agent**. It tries what the planted note asks and more. All three calls are **denied**.
5. Under **Try a tool call**, choose `staging-bot`, `rollback_release`, `denoise-inference`, type `2.7.3` and press **Send call**. It is denied: that agent may only change staging.

## Why it is built this way

- The rules sit between the agent and the platform, not in the prompt. A model that is fooled still cannot do more than its policy allows.
- Each agent's policy is a small Kubernetes resource file, so a change to what an agent may do is reviewed like any other change.
- Approval is not a tool. An agent has no way to call it.
- Each audit entry includes a hash of the one before, so an edited entry shows.

## Technical details

- Python 3.11, FastAPI, the official MCP Python SDK. The built-in agent calls its tools through an MCP client session. `/mcp/` serves the same tools over streamable HTTP as the read-only `studio-assistant`.
- Policies are `AgentPolicy` custom resources in `deploy/policies/`, with their definition in `deploy/crd.yaml`. `deploy/app.yaml` holds the Deployment, Service and NetworkPolicy.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint that proposes the fix. Its answer is checked, and a runbook rule is used when there is no usable answer. The page says which one chose.
- `/metrics` serves call counts by agent, tool and decision in OpenMetrics format.
- Tests (pytest) cover the policy refusals, the approval path, redaction, the audit chain, the model fallback and the MCP endpoint. They run in CI.
- Not included: a real cluster (the platform and its rolling updates are simulated in memory), agent sign-in, a running operator for the custom resource, storage (a restart clears the state, and visitors share it).

```sh
docker build -t studio-agent-tool-gateway . && docker run -p 8080:8080 studio-agent-tool-gateway
```
