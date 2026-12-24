# Business request to a governed Copilot agent

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://copilot-agent-solution-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Node 22](https://img.shields.io/badge/Node.js-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A team at an asset manager asks for an assistant: answer policy questions, log requests, get
them approved. This app turns that request into an agent design, checks it against data rules,
tests it and moves it from development to production.

**Live demo: [copilot-agent-solution-desk-demo.tanglement.dev](https://copilot-agent-solution-desk-demo.tanglement.dev)**

The screens are in Spanish. All policies, requests and data are invented. The app models the
ideas of Copilot Studio and Power Platform and does not connect to Microsoft 365. The first
visit after a quiet spell can take a minute to load.

![Governance screen showing a data loss prevention finding for Dropbox](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/copilot-agent-solution-desk/docs/governance.webp)

## Try it

1. Keep the example **Gastos y viajes** and press **Diseñar agente**. You see the flow, the knowledge sources and the Dataverse table.
2. Open **2. Gobierno**. It shows **Incidencias: 1**: company data is mixed with Dropbox. Untick **Dropbox** and the count goes to 0.
3. Open **3. Probar el agente** and press **¿Cuál es el límite de hotel en Madrid?**. The answer cites passage G-1. Then press **¿Puedo llevar mi perro a la oficina?**: the agent hands it to a person.
4. Press **Ejecutar pruebas**. It reports **5 de 5 superadas**.
5. Open **4. Publicar**, press **Publicar en Pruebas**, then **Publicar en Producción**. It is refused until **Quién aprueba** is **Revisor de la plataforma**.

## Screens

| Screen | What it does |
|---|---|
| 1. Requisito | Three example requests, editable. The design follows the words in the text |
| 2. Gobierno | Connector groups, human approval and sharing, with findings and a fix for each |
| 3. Probar el agente | Questions with cited sources, and five acceptance cases per example |
| 4. Publicar | Development, test and production, with a log and a JSON manifest download |

## How the AI is kept honest

**The model writes from one passage.** Word overlap picks the passage first. With no matching passage the model is not called. The limit: a question that shares a word with an unrelated passage gets that passage.

**A figure that is not in the source is not shown.** The server compares the numbers written in digits and shows the quoted passage when one differs. It does not check words, or numbers spelled out.

**The model takes no actions.** A request to log something returns a description of the row it would prepare. No row is written.

**Promotion rules run on the server.** It repeats the data review and the acceptance cases before moving a stage. The current stage comes from the browser, so this shows the rule and is not a security boundary.

![The agent answering with a cited source and the acceptance results](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/copilot-agent-solution-desk/docs/agent.webp)

## Architecture

```mermaid
flowchart LR
  UI[React screens] -->|review, tests, promote, ask| API[Node server]
  UI --> CORE[Rules and retrieval]
  API --> CORE
  API -->|one passage and the question| GW[Model gateway]
  GW --> API
```

## Stack

| Part | Choice |
|---|---|
| Screens | React 19, TypeScript, Vite |
| Server | Node 22, its built-in HTTP server |
| Rules, retrieval, tests | Plain TypeScript shared by both, in `src/core` |
| Model | Any OpenAI-compatible gateway, optional |

## Run it

Needs Node 22.18 or newer.

```bash
npm ci
npm test
npm run build
npm start   # http://localhost:8080
# optional model: LLM_GATEWAY_URL=https://your-gateway npm start
```

## Technical details

- **Data groups:** connectors are business, non-business or blocked. A blocked one is a finding, and so is mixing the first two. The grouping here is an example policy.
- **Other checks:** writing to Dataverse needs an approval step. A confidential source cannot be shared with the whole company.
- **Model:** the gateway may answer with a small fallback model, and the screen says so. With no model, or no reply in 25 seconds, the answer is the quoted passage. Acceptance cases do not call the model.
- **Privacy:** the server keeps nothing between requests. Questions are sent to the model gateway, so type nothing private.
- **Tests:** `test/engine.test.ts` covers the data rules, retrieval, promotion, the figure check and input parsing.
- **Not included:** Power Apps screens, Power Fx, real connectors, sign-in and real environments.
