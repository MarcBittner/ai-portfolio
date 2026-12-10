# Charging depot stall agent

A live board for an electric truck fleet's charging depots. 120 chargers across three sites report status every few minutes. When a truck stops charging, a charger faults, a charger goes quiet, or a truck is on course to leave short of the charge its route needs, the board flags it. An agent then drafts the fix, and an operator approves it with one click.

**Live demo:** https://charging-depot-stall-agent.demo.tanglement.ai

![Board with a stalled charger and the agent's proposed restart](docs/screenshot.png)

## Try it (about 3 minutes)

1. Open the live demo and press **Play**. Every two seconds is five minutes at the depots. Within about ten seconds BAY-07 stops delivering power, RIV-12 reports a ground fault, and a little later RIV-05 stops reporting.
2. On **BAY-07 (stalled)** press **Ask the agent**. The model picks a fix from the actions allowed for that problem and writes a short note. The exact charger commands it would send are shown under the note.
3. Press **Approve**. BAY-07 charges again on the next tick and the decision is logged.
4. On **RIV-12 (fault)** ask the agent again. A faulted charger cannot be restarted remotely, so the fix is to move the truck to a free charger at the same site and take RIV-12 out of service.
5. **NOR-18** is charging, but slowly, because the Nordhamn site is at its power limit. At that rate it leaves with about 73% and its route needs 85%. Approving "raise priority" gives it full power within the site limit.
6. Scroll to **Detector and gate eval**. The look-alikes are not flagged: a truck that stopped because it is full, a charger turned down by the site power limit, a truck plugged in a few minutes ago.
7. Switch **Locale** to Svenska: times and numbers follow the operator's locale.

## Why it is built this way

- **Code decides, the model drafts.** Whether a charger is stalled, faulted, offline or will miss its departure is decided by small, tested rules over the charger data. The model never decides that something is wrong.
- **The model's fix is checked before anyone sees it.** It must pick an action allowed for that problem, a move must target a free charger at the same site, and its note may only name the chargers involved. If any check fails, the board shows the rules-based plan instead and says why the model's draft was rejected.
- **Nothing happens without an operator.** Every action is a proposal until someone approves it, and every approval or rejection is logged with the charger commands it sent.
- **Honest labels.** Each proposal says whether a model drafted it (and which one) or the rules plan answered because no model was available.
- **A visible eval.** 18 labelled charger snapshots, including look-alikes, and 8 model replies, including an injected "reset every charger", are scored on every run. The page shows the table.

## Run it locally

Needs Node 22.18 or newer (it runs TypeScript directly).

```bash
npm install
npm start            # http://localhost:8080
npm test
npm run eval
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to have a model draft the fixes. Without it, the rules plan answers and the page says so.

## Technical details

- **Stack:** TypeScript on Node 22 (no build step), GraphQL (`graphql` reference implementation) over `node:http`, one static HTML page. No database: each visitor gets an in-memory depot (capped at 300 visitors).
- **API:** `POST /graphql`. Queries: `clock`, `sites { chargers { session } }`, `alerts`, `proposals`, `audit`, `evalReport`. Mutations: `tick(minutes)`, `propose(alertId)`, `decide(alertId, approve)`, `reset`. The page uses only this API.
- **Simulation** (`src/fleet.ts`): seeded chargers and sessions, 5-minute steps. Each step splits the site power limit: priority sessions are served first, the rest share what is left in proportion to what they can take. State of charge follows from the power. Three scripted incidents (EVSE suspend, ground fault, lost heartbeat) arrive in the first 20 minutes.
- **Detection** (`src/detect.ts`): offline when no heartbeat for 15 minutes; fault when the charger reports Faulted with a truck plugged in; stalled when a truck below its target has drawn under 1 kW for 10 minutes; will-miss-departure when the charge projected at departure at the current rate is below what the route needs. A truck plugged in under 10 minutes ago is not judged yet.
- **Agent** (`src/agent.ts`): the model gets only the flagged charger's facts (status, error code, power, charge, departure, allowed actions, the nearest free charger) and replies in JSON. `validate()` checks the action against the allow list, the move target against the site's free chargers, and every charger id in the note. The charger commands (OCPP 1.6 style: `RemoteStopTransaction`, `RemoteStartTransaction`, `Reset`, `ChangeAvailability`, `SetChargingProfile`) are built by code from the approved action, never taken from the model.
- **Model:** calls go through the portfolio's shared LLM gateway (OpenAI-compatible `/v1/chat/completions`, `max_tokens` 90, temperature 0). On the demo host that is a small CPU model, so a draft takes 10 to 40 seconds; the label on each proposal names the model that answered.
- **Eval** (`src/eval.ts`, `npm run eval`): per-class precision and recall for the detector, and accept/reject for the action gate. It exits non-zero on any miss and is part of the test suite.
- **Deploy:** `Dockerfile` (tests run in the build stage), listens on `$PORT`, `GET /health`, 256 MB.
