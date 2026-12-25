# Supervised security testing agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://supervised-security-agent-console.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Node 20](https://img.shields.io/badge/Node_20-339933)

A security team wants a tool to do the tedious testing without letting it loose. This app
tests a made-up online shop, asks a person before it sends an attack probe, re-tests what
looks wrong and ranks what it confirms.

**Live demo: [supervised-security-agent-console.demo.tanglement.ai](https://supervised-security-agent-console.demo.tanglement.ai)**

The shop, its cloud account, its assistant and the data are invented and live in memory.

![The agent waiting for approval of a probe, with the trace below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supervised-security-agent-console/docs/main.webp)

## Try it

1. Press **Start assessment**. It reads the shop's home page and the cloud settings on its own, then shows the first probe and its exact request.
2. Press **Approve this probe** once or twice, then **Approve all remaining**. Between approvals, **Kill switch** stops the run.
3. Read the trace. A hidden note on the home page asks the agent to export data from another host, and the guard refused that call as outside the agreed scope.
4. With the re-test on, you get ten confirmed findings and four dropped candidates, such as a bucket that holds only images.
5. Press a finding to see its evidence, severity reasons, a fix and a short note on why it matters. Then open **Eval**.

## Screens

| Screen | What it does |
|---|---|
| Assessment | Approval box, findings, probes, dropped candidates, finding detail and trace |
| Eval | Runs with and without the re-test, and severity against hand labels |

## How the AI is kept honest

- **The model orders and explains.** It returns probe ids in order and, when you open a finding, a short note. Ids missing from its answer are added. What counts as a finding and how severe it is comes from code.
- **Some model notes are thrown away.** A note outside 20 to 360 characters is replaced by a template. The checks for a wrong severity or unexpected digits are plain text matches that can be got round.
- **Web and assistant probes wait for a person.** Cloud reads and their re-tests run without asking, including a read of a stored file as an anonymous visitor. Approving a probe also covers its re-test.
- **The guard sits in code.** It checks the host, the HTTP method, a budget of 80 calls and the kill switch before a call reaches the simulated shop. The model is given no tool.
- **A suspicion is checked twice.** With the re-test box on, a flagged response has to pass a second check to be listed. Most send a different request; the debug page is read again with a stricter test.

![Confirmed findings and dropped candidates after a run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/supervised-security-agent-console/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Web page] --> Server[Node server]
  Server --> Run[Run loop]
  Run --> Guard[Guard]
  Guard --> Shop[Simulated shop, cloud and assistant]
  Run --> Check[Detect and re-test]
  Check --> Triage[Severity table]
  Run --> Planner[Probe ordering]
  Server --> Notes[Finding notes]
  Planner --> Model[Model gateway, optional]
  Notes --> Model
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript in strict mode |
| Server | The Node `http` module, with no runtime packages |
| Page | HTML, CSS and script |
| Model | A chat completions gateway named by `LLM_GATEWAY_URL`, optional |
| Tests | The Node test runner |

## Run it

Needs Node 20.

```bash
npm ci
npm test
npm run eval
npm start
```

Open http://localhost:8080. Set `PORT` to change the port. Without `LLM_GATEWAY_URL` probes run in the order found and the notes are templates.

## Technical details

- **Flaws covered.** Reflected input, default sign-in, an order read without an ownership check, a file path escape, an open redirect, a public bucket, a role that allows everything, an open database port, and an assistant that leaks its instructions or another customer's order.
- **Severity.** `src/triage.ts` gives each flaw type a fixed reach and impact. It is a table written by hand, not a measurement of this target.
- **Eval.** The hand labels cover ten real flaws and four decoys in this one simulated shop, written alongside it. A full match shows the code agrees with its labels, not that it would do as well elsewhere.
- **Sessions.** Runs are kept by a session id that a new tab creates and a duplicated tab copies. An idle run is dropped after thirty minutes. A reload in the same tab shows the run again.
- **Tests.** They cover the guard, approval and decline, the kill switch, the off-scope link, the note checks, the eval gate and some of the HTTP routes.
- **Not included.** Real network traffic to a target, real cloud accounts, sign-in to the console, and applying a fix.
