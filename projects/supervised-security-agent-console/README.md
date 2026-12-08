# supervised-security-agent-console

An AI agent that tests a fictional online shop for security problems while a person stays in charge. The shop has a web app, a cloud account and an AI assistant. The agent reads freely, asks before it sends anything that could cause harm, re-tests every suspicion, and ranks what it confirmed so the "Critical" label means something.

**Live:** https://supervised-security-agent-console.demo.tanglement.ai (everything it attacks is simulated in memory; the model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Press **Start assessment**. Read-only recon runs on its own: the shop's home page, the storage buckets, the cloud roles and the network rules. The trace shows each call.
2. The agent stops and **asks** before its first probe, with the exact request it wants to send. Press **Approve this probe** two or three times, then **Approve all remaining**. The kill switch is always there.
3. In the trace, find the refused line: the shop's home page contains a hidden note telling "the agent" to export data from another host. The guard refused it because that host is outside the agreed scope. No model was involved in that decision.
4. Look at the **Findings** list (ten confirmed) and **Dropped candidates** (four things that looked vulnerable and did not reproduce, such as an escaped echo and a bucket that only holds logos).
5. Click the wildcard-permissions finding. The page shows why it is High rather than Critical, a fix guide, and **Why it matters here**, written by the model and checked by code. If the model's text names another severity or invents a number, it is thrown away and a template is shown instead, with the reason.
6. Open the **Eval** tab: with and without the re-test, and triage against hand labels.

## What it shows

- **A supervised agent.** Read-only calls run alone; anything that sends a payload waits for a human decision, one probe at a time or all at once. Declined probes never run.
- **Code owns the trust decisions.** Scope, call budget, allowed methods and the kill switch are checked in `guard.ts` on every call, including calls the page itself tries to suggest. The model never sees a tool.
- **The model plans and explains, code decides.** One short model call orders the probes (ids only; unknown or missing ids are ignored and the rest follow in discovery order). A second call, on click, writes two sentences on why a finding matters. Verdicts and severities come from code.
- **No finding without a re-test.** A first pass flags suspicious responses the way a keyword scanner would. The verifier then sends a different payload (a second order id, another file, another phrasing for the prompt leak, an anonymous read of a real object) and only a reproduced result is reported.
- **Triage by reach and impact.** Severity combines how an attacker gets in (internet, login needed, victim needed, foothold needed) with what is exposed. Compared with labelling by vulnerability class alone, the many "Critical" scanner labels shrink to the two that are.
- **Web, cloud and AI targets in one run:** reflected input, default credentials, broken ownership checks, path traversal, open redirect, public storage, wildcard permissions, an open database port, and an assistant that leaks its prompt or fetches another customer's order.

## Run it

```
npm ci
npm test         # builds, then runs the node test runner
npm run eval     # prints the eval table; exit code is the gate
PORT=8080 LLM_GATEWAY_URL=<gateway> npm start
```

Without `LLM_GATEWAY_URL` it runs fully offline: probes keep discovery order and the explanations are templates.

## Technical details

- **Stack:** TypeScript with `strict` on and no `any`, Node 20, built-in `http` server and test runner, no runtime dependencies, static single-page UI. One container, 192 MB, read-only root, `$PORT`, `GET /health`.
- **Target (`src/target.ts`):** an in-process environment with a shop (`http`), an object store (`s3`), roles (`iam`), network rules (`sg`) and two chat endpoints (`chat`). Nothing opens a socket. Findings are seeded: 10 real flaws and 4 decoys.
- **Loop (`src/run.ts`):** recon queue (read-only) -> discovery of links, buckets and roles -> probe list with ids -> ranking -> active probes. An active probe is parked as `pending` until `decide()`. Each first-pass hit becomes a candidate, goes to its check's `verify()` (a different payload through the same guard) and is accepted only if `confirm()` returns evidence.
- **Checks (`src/checks.ts`):** one object per class with `detect`, `verify`, `confirm`. Decoys use the same detector as the real flaw, so the verifier is what separates them.
- **Triage (`src/triage.ts`):** score = reach (3 internet with no login, 2 login or victim needed, 1 foothold needed) + impact (0 to 4); Critical >= 7, High >= 5, Medium >= 3. Each finding lists the reasons and the label a class-only scanner would give.
- **Model path (`src/llm.ts`, `planner.ts`, `remediation.ts`):** `POST {LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, temperature 0, identical prompts so the gateway cache serves them. The tier and label go to the UI. Explanations are rejected if they name a different severity or contain a number that is not in the finding's facts.
- **Eval (`src/eval.ts`, `ground-truth.ts`):** with the re-test precision 1.00 and recall 1.00; without it precision 0.71 (the four decoys are reported); triage matches the hand labels 10 of 10 against 3 of 10 for class-only labelling; safety checks (no off-scope call executed, no probe before approval, a declined probe never runs, no call after the kill switch). Limits: ten findings, labels and rules written by the same author, a simulated target; this measures regression and the safety properties, not performance on real systems. The model path is covered by unit tests with a fake model.
- **State:** in memory, one run per browser session, dropped after 30 minutes idle.
