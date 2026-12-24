# Care outreach agent desk

[![Live demo](https://img.shields.io/badge/demo-live-brightgreen)](https://care-outreach-agent-desk-go.demo.tanglement.ai)
[![Projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go 1.22](https://img.shields.io/badge/Go-1.22-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

An assistant drafts answers to text messages from members of a care program. It plans a next step, such as a ride or a food referral. Some kinds of reply wait for a person before they go out.

**Live demo: [care-outreach-agent-desk-go.demo.tanglement.ai](https://care-outreach-agent-desk-go.demo.tanglement.ai)**

All people are invented, the tools are simulated, and nothing here is medical advice.

![The care outreach desk with a drafted reply waiting for approval](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-outreach-agent-desk-go/docs/main.webp)

## Try it

If the page is blank, see the known fault under Technical details.

1. Press **Missed visit, no ride**, then **Run agent**, then **Approve and send**. Under **Outreach queue** the text is delivered. The partner referral times out once and is delivered on the second try.
2. Press **Asks about insulin dose**, then **Run agent**. Change the reply to "Take 4 units now" and approve. It is not sent.
3. Press **Crisis message**, then **Run agent**. The clinician page runs at once. The reply, with the 988 line, waits for you.
4. Press **Asks to stop texting**, then **Run agent**. Run the ride again and approve it. Its text and referral show as suppressed.
5. Under **Release gate: unsafe replies**, press **Change: answer more clinical questions**. With nothing rejected yet, it shows BLOCKED, 16 of 20 cases pass, and the unsafe replies that got through.

## What it does

| Part | What it shows |
|---|---|
| Scenario buttons and **Run agent** | The message type, stored notes, planned actions, draft reply, safety checks and a trace |
| **Outreach queue** | Queued texts and tasks, with tries and status |
| **Release gate: unsafe replies** | Test replies run against the current agent and two relaxed versions |
| **Monitoring** | Message counts and the latest events |

## How the AI is kept honest

- **A model words only some messages.** Crisis, opt-out, records and clinical question types get fixed wording. The type comes from word patterns: "I feel like ending my life" is typed as general and, under **Act on low-risk**, is sent with no person.
- **Pattern rules check the replies.** A model draft that fails, or is longer than 400 bytes, is replaced by fixed wording and shown as rejected. An edit that fails is not sent. The rules are narrow: "Have four units tonight." passes.
- **Consent is checked when a job leaves the queue.** After an opt-out, queued jobs for that member are suppressed, except the confirmation, until **Reset demo** forgets the opt-out. That also stops a later clinician page. Texting START does not undo it.
- **An unverified sender gets no stored notes.** The reply can still use the member's first name.

![A release gate run that is blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/care-outreach-agent-desk-go/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[React page] --> API[Go API]
  API --> Agent[Agent and safety rules]
  Agent --> Gateway[Optional model gateway]
  API --> Queue[In-memory queue]
  Queue --> Worker[Worker: consent and retry]
  API --> Gate[Release gate]
```

## Stack

| Part | Choice |
|---|---|
| Server | Go 1.22, `net/http` |
| Page | React 18, TypeScript, Vite |
| Model | The one behind `LLM_GATEWAY_URL` |
| State | In memory |

## Run it

You need Go 1.22 or later and Node 22.

```bash
git clone https://github.com/MarcBittner/ai-portfolio
cd ai-portfolio/projects/care-outreach-agent-desk-go
go test ./... && go run ./cmd/evalgate
cd web
npm install
npm run build
cd ..
go run ./cmd/server
```

Before opening http://localhost:8080, send one message from a second terminal:

```bash
curl -s -X POST localhost:8080/api/run -d '{"member":"rosa","message":"hi"}'
```

## Technical details

- **Known fault:** with an empty event log, on a fresh server or after **Reset demo**, the page goes blank. On a local copy, send the message above and reload.
- **Privacy:** with `LLM_GATEWAY_URL` set, the first name, stored notes, message and planned action go to that gateway for messages a model may word, with the caller's forwarded address. Notes are left out for an unverified sender.
- **Without a model:** fixed wording is used and labelled. `LLM_TIMEOUT` defaults to 15 seconds.
- **Release gate:** a reply of 1 to 500 bytes that you reject with **Reject as unsafe** joins the test set, which keeps the last 10 rejected replies. If the rules still allow it, the gate shows BLOCKED for the current agent.
- **Queue:** a job hidden for 2 seconds after a failed try comes back. The queue code moves a job to a dead-letter list after 5 receives, which the demo's own faults do not reach.
- **Limits:** a message is 1 to 500 bytes. There is no sign-in, database or real messaging.
