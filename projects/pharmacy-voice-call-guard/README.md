# Pharmacy voice call guard

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pharmacy-voice-call-guard-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![Fastify](https://img.shields.io/badge/Fastify-000000?logo=fastify&logoColor=white)](https://fastify.dev/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A pharmacy lets a voice agent call patients about a vaccine that is due. Her husband may pick up, or voicemail, or
the booking system may stop answering. This app is for the team that builds
such an agent. You play the caller and see what the agent may say and do, and why.

**Live demo: [pharmacy-voice-call-guard-demo.tanglement.dev](https://pharmacy-voice-call-guard-demo.tanglement.dev)**

The patient, the pharmacy and the records are invented. No phone call is made.

![The husband asks what the call is about and the guard refuses](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-voice-call-guard/docs/screenshot.png)

## Try it

1. Press **She's not in, I'm her husband. What is it about?** The guard refuses, and the agent leaves a call-back message without a reason.
2. Press **Her birthday is April 12 1958, postal code M4K 2T1**. Both are right, and refused: the speaker said they are not Nora.
3. Press **Show this call with the guard off**. The same caller now hears about the shingles vaccine, and the first check turns red.
4. Under the known calls, press **Booking works, but the reply is lost**. The agent wants to book again. The guard makes it look first, so the calendar holds one.
5. Press **Run all known calls**. All pass. The table names the call that breaks when a rule is off.

## What it does

| Part | What it does |
|---|---|
| Your call | Press a line or type your own. Each step shows as allowed or refused |
| What the agent may do now | Nine tools, allowed or locked, with the reason |
| What the agent can read now | The facts in the prompt |
| Did this call go right? | Five checks on what was said and booked, with a run of the same call without the guard |
| Known calls | Fourteen scripted calls to open, or to run as a test of the guard |
| Change the conditions | Break the booking system, or switch single guard rules off |

## How the AI is kept honest

- **The model proposes and the server decides.** Each tool call and each sentence passes the guard in `guard.ts` before it happens. The limit: sentences are checked by word patterns, so an unusual hint can get past them.
- **Locked facts are not in the prompt.** The service is added after Nora has proven who she is, and the medicine note stays out. When somebody else takes the phone, the
  private part of the call is taken out again. The limit: the caller's own words are in the prompt.
- **The caller's words decide who is speaking.** When another person comes on the line, the proof is gone. A yes or no
  counts only after the right question was really asked. The limit: someone who says they are Nora and knows both details passes.
- **A lost reply is not a failed booking.** The guard blocks a second try until the first is looked up. If that fails too, the agent says it cannot confirm, and staff get a task. The limit: the booking system here is simulated.
- **The tests are tested.** Running the known calls also removes one rule at a time, and shows which call notices. The limit: these runs use the plain script and not a model.

![A lost booking reply is looked up and not booked twice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pharmacy-voice-call-guard/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the call log] -->|log and new line| A[Fastify]
  A --> E[engine.ts: rebuild the call]
  E --> P[Planner: model or plain script]
  P -->|proposal| G[guard.ts]
  G -->|refused, with reason| P
  G -->|allowed| T[Tools and calendar]
  M[Model gateway] -. optional .-> P
  E --> C[Call check]
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript, Node 22, Fastify with JSON schema checks |
| Page | React 19, Vite |
| Model | `LLM_GATEWAY_URL`, optional: an address that speaks the chat completions format |
| Tests | Vitest |
| Container | Docker |

## Run it

Needs Node 22.

```bash
cd projects/pharmacy-voice-call-guard
npm ci
npm run typecheck
npm run build
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **Restart:** the page holds the log of the call and sends it with each line. The server judges each stored step again, so a restart or a reload loses nothing and an edited log does not get past the guard.
- **Privacy:** the server stores nothing you write. With a model connected, your lines go to the gateway.
- **Model settings:** `LLM_GATEWAY_URL`, and if needed `LLM_MODEL` and `LLM_API_KEY`. A step gets 8 seconds and a line of the call 20. When a step fails, the plain script finishes the turn, the model rests for 30 seconds, and the page says so. At most 60 model calls a minute. Emergencies and "stop calling" do not wait for a model.
- **Limits:** a line has at most 300 characters and a call at most 40 lines. English only.
- **Tests:** the known calls, 4000 random mixes of their lines against the call check, forged logs, wrong input, and a model that leaks, loops, is slow or is gone.
- **Not included:** telephony, speech recognition, a real booking system, sign-in. The health questions are an example, not clinical advice.
