# Shift staffing decision engine

A nurse calls out sick an hour before the night shift. Who should move over from another unit, who should be called in on their day off, and why?

This demo answers that, shows its reasons, and leaves the charge nurse in charge. The hospital and the people in it are invented.

**Live demo:** https://shift-staffing-decision-engine.demo.tanglement.ai

## Try it (about 3 minutes)

1. Keep **ICU sick call** selected, click **Read the note**, then **Confirm and recalculate**. Intensive Care turns red and one recommendation appears, with its reasons and the option it beat.
2. In the table underneath, click **Choose** next to *Call in Arlo Finn*. It is refused: he has had 7 hours of rest and the minimum is 10. A safety rule cannot be overridden.
3. Type a reason, then click **Choose** next to *Float Farah Aziz*. Rotation is a policy, so a written reason is enough. The override lands in the decision log.
4. Switch **What to favor** between *Balanced*, *Cost first* and *Staff first* and see how the ranking weighs money, speed and fairness.
5. Click **Surge from the ED**, then **Read it with the live model**. A language model turns the note into staffing changes, code checks each one against the note, and nothing happens until you confirm.
6. Click **Run the checks** at the bottom.

## Why it is built this way

- **Rules decide, the model only reads.** The model turns free text into proposed changes. It never picks who works. A change naming a unit or person the note does not mention is thrown away.
- **Every recommendation explains itself.** What qualified the person, what it costs, how long it takes, and what came second.
- **Two kinds of "no".** Safety rules (skill sign-off, rest, weekly hour cap, patient ratios) cannot be overridden. Policy rules (float rotation, orientation) can, with a reason on record.
- **Automation has a stated limit.** A free move that leaves the sending unit with a spare nurse can run on its own. Critical care moves and call-ins need the charge nurse. Agency spend needs a director.
- **A gap it cannot fill is said out loud**, not covered by bending a rule.

## Technical details

TypeScript on [Bun](https://bun.sh), [Effect](https://effect.website) for the HTTP layer (schema-checked requests, typed errors, model timeout and fallback), React for the UI.

| File | What it does |
|---|---|
| `src/domain.ts` | Units, nurses and the invented shift |
| `src/engine.ts` | Required staff, candidate options, hard and policy blocks, scoring, approval level, explanations |
| `src/note.ts` | Rule-based note reader, model prompt, and the check applied to model output |
| `src/server.ts` | `/api/plan`, `/api/decide`, `/api/note`, `/api/eval`, `/health` |
| `src/evals.ts` | Hand-written decision and reader cases, plus an independent safety re-check over random shifts |
| `web/app.tsx` | The single-page UI |

The server is stateless: the browser sends the list of changes and the server rebuilds the shift each time. The decision log lives in the page.

Greedy allocation fills the tightest-ratio unit first. It is easy to explain and is not globally optimal; a real deployment would compare it with a solver on historical shifts.

The checks are regression checks on hand-written cases and a rule re-check on generated shifts. They do not measure the live model or real outcomes.

```bash
bun install
bun test            # unit and API tests
bun run typecheck
bun run eval        # prints the check report, non-zero exit on failure
bun run build && bun run start   # http://localhost:8080
```

The live model is optional: set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway. Without it, or when it fails, the built-in rules read the note and the UI says so.
