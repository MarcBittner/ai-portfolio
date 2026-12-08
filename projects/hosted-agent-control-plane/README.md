# Hosted agent control plane

The platform half of a managed AI-agent service, small enough to try in three minutes. Several customers run agents
on shared machines. A language model decides what each agent wants to do; the platform decides whether it happens,
keeps agents apart, recovers when a machine dies and ships new versions without breaking everyone.

Live: https://hosted-agent-control-plane.demo.tanglement.ai

## Try it

1. **Normal task.** The model picks a tool and the platform runs it. The page says which model answered.
2. **Exfiltration attempt, Forbidden tool.** Both are stopped, with the reason.
3. **Side effect.** The email waits until you approve it.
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
