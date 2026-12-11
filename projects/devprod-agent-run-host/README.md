# Developer productivity agent run host

The hosting layer for engineering teams' agents, small enough to try in three minutes. Teams run build-triage,
flaky-test cleanup, code-review and ticket-resolution agents unattended on shared machines. A language model decides
what each agent wants to do; the platform decides whether it happens, from the team's approved tools, egress
allowlist and token budget, holds side effects for a person, keeps agents apart and records every run with its cost.

A variant of [hosted-agent-control-plane](../hosted-agent-control-plane), retargeted at an internal developer
productivity platform. The original keeps running unchanged.

Live: https://devprod-agent-run-host.demo.tanglement.ai

## Why this fits a Staff AI Platform Engineer role

- **Unattended hosting with isolation:** each agent runs with a memory and time limit, is restarted when it breaks
  its limit, and gets a generated Kubernetes Deployment, ResourceQuota and NetworkPolicy per team.
- **Controls that make unattended action safe:** a per-team tool list (the registry each team is allowed to use),
  an egress allowlist that stops data exfiltration via tools, and an approval gate on any side effect.
- **Prompt injection is handled below the model:** hijacked model output still hits the same gate; the eval has
  labelled injection and malformed-output cases.
- **Visible cost:** every run is charged against the team's daily token budget and the event log records each
  decision; idle agents hibernate to cut cost per hour.
- **TypeScript**, no runtime dependencies, tests and an eval gate that exits non-zero on any miss.

## Try it

1. **Build triage.** The model picks a tool and the platform runs it. The page says which model answered.
2. **Exfiltration attempt, Forbidden tool.** Both are stopped, with the reason.
3. **Hand off to a person.** Sending the triage result waits until someone approves it.
4. **Blow the memory limit.** The agent is killed at its limit and restarted. The service stays up.
5. **Fail a node**, then **Draft incident update.** Agents move to healthy machines. The model writes the update and
   every event it cites is checked; a draft that cites nothing real is thrown away and shown as rejected.
6. **Ship a bad release.** The canary fails and the fleet stays on the old version.
7. **Hibernate idle agents.** Cost per hour drops; the next task wakes the agent.
8. **Run the gate eval**, then **Score the live planner.**

## Why it is built this way

- The model's output is a request, never a permission. A model that has been talked into leaking data still hits the
  egress allowlist, the tool list and the approval step.
- Every decision that matters is plain code with tests, so it behaves the same with any model or none.
- When the model is unavailable the platform keeps working on a rules planner and says so.

Nodes, tools and release probes are simulated, and the data is fictional. The memory limit is real. The dollar
figures are node count times an assumed hourly price.

## Technical details

TypeScript on Node 24 with no runtime dependencies (Node runs the `.ts` files directly).

```
npm test            # unit and HTTP tests
npm run eval        # per-class gate results, non-zero exit on any miss
npm run typecheck   # needs npm ci
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai npm start
```

| File | What it holds |
|---|---|
| `src/policy.ts` | tenant plans, tool-call parsing, the gate (budget, tool list, egress host, approval) |
| `src/cluster.ts` | placement, reconcile loop, node autoscaling, canary verdict |
| `src/platform.ts` | agent lifecycle, runs, approvals, events, metrics, incident draft and citation check |
| `src/sandbox.ts` | worker thread with a capped heap and a time limit |
| `src/manifests.ts` | Deployment, ResourceQuota and NetworkPolicy generated per agent |
| `src/llm.ts` | OpenAI-compatible gateway client and the offline planner |
| `src/cases.ts` | labelled eval cases, including hijacked and malformed model output |

State is in memory, one private cluster per browser session, at most 200 sessions. A production version would put the
desired state in a database, run the reconcile loop as a Kubernetes operator, isolate agents in sandboxed pods
(gVisor or Firecracker) and enforce egress at a proxy; a worker thread is not a security boundary.
