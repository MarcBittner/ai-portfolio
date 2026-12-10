# Flight test log viewer

After a test flight, the first question is when the aircraft stopped doing what it was told, and what happened just before. This viewer puts telemetry, operator commands, acknowledgements and faults on one timeline and marks that moment.

**Live demo:** https://flight-log-divergence-viewer.demo.tanglement.ai

All flights are synthetic, for a fictional long-endurance aircraft.

- **Expected against measured.** The commands the operator sent are turned into the altitude, airspeed and heading the aircraft should show. The shaded band is that expectation; the black line is what was measured.
- **One first divergence.** A single noisy sample is ignored. A departure that lasts five seconds is flagged, with the time it started.
- **What happened before it.** Faults and unacknowledged commands from the previous minute are highlighted. They are shown as timing, not as proven cause.
- **A checked AI debrief.** A model can word the finding. Its note is shown only if every event it cites exists and every number it states is in the log.
- **Detector changes are tested.** Forty labelled flights decide whether a detector ships.

## Try it (about three minutes)

1. Open the live demo. A climb that falls short is already loaded, with the divergence marked.
2. Press **Command that never arrived**: the link fades, the turn command gets no acknowledgement, and heading diverges.
3. Press **Slow loss of airspeed**: nothing was logged beforehand, and the viewer says so.
4. Press **Clean flight**: no divergence, despite a few spikes in the altitude data.
5. Press **Draft with AI** on a flight with a divergence. The free model is small and shared; if it is busy or its note fails the check, you get the rules summary and the reason.
6. Under **Should this detector ship?**, switch to **single-sample** and watch the noise block it.
7. Delete an acknowledgement line in the log at the bottom and analyze again.

## Run it

```bash
npm ci
npm test
npm run eval          # per-flight-type results and the ship / block decision
npm run build && npm start
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the AI note.

## Technical details

TypeScript throughout: a Node HTTP server with no runtime dependencies and a React front end that draws the timeline as plain SVG.

| File | What it does |
|---|---|
| `src/log.ts` | Reads one JSON object per line, reports bad lines, re-sorts out-of-order ones |
| `src/analyze.ts` | Expected track from commands, divergence detection, event timeline, rules summary |
| `src/model.ts` | One model call, and the check that rejects unknown citations and invented numbers |
| `src/sim.ts` | Seeded synthetic flights with an injected problem |
| `src/evals.ts` | 40 labelled flights, per-type results, the release gate |
| `src/app.ts` | HTTP API and static files |

**Expected track.** Each command takes effect two seconds after it is sent and moves its value at a fixed rate (2.5 m/s of climb, 0.5 m/s² of airspeed, 3 degrees per second of turn). Tolerances are 15 m, 2.5 m/s and 12 degrees. Heading error wraps through north.

**What the scores mean.** The test flights come from the same simulator the detector was tuned against, so a full score guards against regressions. It does not measure accuracy on real flight data.

**Limits.** The response model has no wind, no autopilot modes and no coupling between axes, so a real aircraft would need rates and tolerances fitted from its own logs. Motor temperature and link signal are displayed but not checked against an expectation. A log is limited to 5,000 lines.
