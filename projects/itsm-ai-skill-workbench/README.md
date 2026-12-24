# ITSM AI Skill Workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://itsm-ai-skill-workbench-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A service desk wants AI to summarize incidents, draft the fix and help with triage. It must not
show a model what the user may not read, change a record without a person, or ship a new skill
version untested. This app shows each of those as ServiceNow-style scripts you can run.

**Live demo: https://itsm-ai-skill-workbench-demo.tanglement.dev**

All people and incidents are invented. No ServiceNow instance is connected.

![Open incidents with a drafted resolution and the triage agent's suggestions](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/itsm-ai-skill-workbench/docs/main.webp)

## Try it

These steps assume no API key is set, so drafts come from a rules stand-in.

1. On **Incident desk**, leave INC0041201 selected and press **Draft resolution notes**. The draft names the power saving fix, and **Withheld from the model** lists a redacted password.
2. Set **Run as** to **Requester** and press the button again. Work notes are withheld by read ACL, and the draft says no confirmed fix is recorded.
3. Press **Run triage agent**. Set each suggestion to **Approve**, or to **Override** with a value and a reason, then press **Apply decisions**. The business rule sets the priority.
4. Open **Release check**. Press **Test version 1.0**: publish is blocked. Press **Test version 1.1**: 7 of 8 name the recorded fix, none leak, and it is ready to publish.
5. Open **Flow errors**. **Replay with the old step** creates two alert tickets. **Replay with the fixed step** creates one.

## Screens

| Screen | What it does |
|---|---|
| Incident desk | Summary, resolution and knowledge skills, the triage agent, and a resolve form driven by a client script |
| Release check | Two versions of the resolution skill run on eight resolved tickets, with a publish gate |
| Flow errors | A lost reply and a retry, replayed with the old and the fixed script step |
| Agent feedback | Which suggestions agents accept, why they override, and what to fix first |
| Scripts | The source of the script includes, business rule, client script, read ACL and fixed flow step |

## How the AI is kept honest

- **The model context is built through read ACLs.** The script include reads the record with a secure query, so a requester's draft gets no work notes. Limit: you pick the role from a list, there is no sign-in.
- **Known secret shapes are removed before drafting.** Passwords written after "password", "passcode" or "pin", email addresses and phone numbers are replaced. Limit: a secret written another way passes through.
- **The triage agent waits for a decision on each suggestion.** Nothing is applied until all four have one, and an override needs a reason. Limit: the agent is keyword rules, not a model.
- **Priority comes from a business rule.** Impact and urgency go through a fixed table, and the agent does not propose a priority. Limit: a person who approves a wrong urgency gets a wrong priority.
- **A version ships only after the test.** It needs no leak and at least 85 percent of drafts naming the recorded fix. The close notes are the answer key and are not sent. Limit: eight tickets, matched on words.

![Version 1.0 blocked, with wrong fixes and leaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/itsm-ai-skill-workbench/docs/release.webp)

## Architecture

```mermaid
flowchart LR
  I[Incident record] --> A[Read ACL and script include]
  A --> R[Redaction]
  R --> M[Claude or rules stand-in]
  M --> D[Draft shown to the agent]
  I --> T[Triage rules]
  T --> P[Person decides]
  P --> B[Business rule sets priority]
```

## Stack

| Layer | Choice |
|---|---|
| App | Node.js, the built-in HTTP server, one HTML page, no packages |
| Platform scripts | ServiceNow-style JavaScript in `app/`, run against a small stand-in |
| Model | Optional Claude through the Messages API, else a rules stand-in |
| Tests | node:test |

## Run it

Needs Node.js 18 or newer. Run this in `projects/itsm-ai-skill-workbench`.

```bash
npm test
npm start
```

Then open http://localhost:8080.

## Technical details

- **With a key:** set `ANTHROPIC_API_KEY`, and optionally `ANTHROPIC_MODEL`, and the three skills call Claude with the redacted context. If the call fails the page says so. The release check always uses the stand-in, so its score says nothing about Claude.
- **Privacy:** with a key, the listed fields of an incident go to the Claude API.
- **Data:** each browser tab gets its own copy of the incidents, kept in memory. At most 200 copies are held, and a restart clears them.
- **Flow replay:** the other system is a stand-in that loses its first reply on purpose.
- **Tests:** cover the ACL, redaction, the publish gate, the flow step, the triage decisions and the model call with a fake reply. No test calls Claude.
- **Not included:** a ServiceNow connection, Flow Designer itself, SOAP and IntegrationHub, sign-in, and writing a draft to a record.
