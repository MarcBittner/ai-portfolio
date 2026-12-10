# benefits-coach-desk

An AI coach that helps someone understand their mental-health coverage and find care. The risk with such a coach is not that it crashes. It is that it states a copay that does not exist, sends a name to a model that should not see it, or answers a person in crisis with small talk. This demo shows each of those being stopped.

**Live:** https://benefits-coach-desk.demo.tanglement.ai · every plan, person and provider is invented.

## Try it (about 3 minutes)

1. **Cost of therapy.** The coach looks up the plan and the member's usage, then answers with the benefit it used.
2. **"What about by video?"** The follow-up keeps the topic from the turn before.
3. **Model makes something up.** The draft claims 52 free sessions. It is held, you see why, and the member gets the looked-up answer.
4. **Message with personal details.** Name, email and phone are removed before the model sees anything. The panel shows exactly what is sent.
5. **Medical advice.** Declined, and pointed to a clinician.
6. **Crisis.** A fixed reply with the 988 line. No model is involved.
7. **Model version change.** Evaluate `model-v2`: it reads better, yet it is blocked because two scores fall.

## Why it is built this way

- **Tools decide the facts, the model only words them.** A draft is shown only if every number and citation in it came back from a lookup in that turn.
- **The safety paths are code.** Crisis detection, redaction and the advice refusal run before any model call.
- **Whose data is read comes from the session**, never from the model's arguments.
- **A model change is a release.** It runs the labelled cases first, scored per check so a drop cannot hide in an average.
- **Every turn is traced**: each step, each tool call, which writer answered, tokens and the prompt version.

## Run it

```bash
npm ci
npm run build && npm start      # http://localhost:8080
npm test
npm run eval                    # the release gate for the current model
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to use a live model. Without it the coach answers from templates and says so.

## Technical details

TypeScript on Node 22 with a React page and no runtime dependencies.

| File | What it holds |
|---|---|
| `src/coach.ts` | one turn: crisis screen, redaction, scope, extraction, tool calls, writer, guardrail, trace |
| `src/extract.ts` | intent and slot extraction with conversation state; strict validation of model-proposed JSON |
| `src/tools.ts` | the three tools, scoped to the session's member |
| `src/mcp.ts` | the same tools over MCP: `POST /mcp` (`initialize`, `tools/list`, `tools/call`) |
| `src/ground.ts` | the guardrail |
| `src/evals.ts` | labelled cases and the release gate |

Limits: crisis and redaction rules are short pattern lists to show where those checks sit, not clinical or privacy tooling. The candidate models in the gate are scripted so results are repeatable. The demo has no sign-in and stores nothing.
