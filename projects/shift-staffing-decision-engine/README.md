# Shift staffing decision engine

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://shift-staffing-decision-engine-demo.tanglement.dev

![main screen](docs/screenshot.png)

A nurse calls out sick an hour before the night shift, and the charge nurse has to decide who moves over from another unit or who gets called in on a day off. This demo reads the note, recommends who should cover, and shows its reasons and why the others were not picked. The charge nurse approves or overrules it, and the staffing numbers follow. The hospital and the people in it are invented.

## Try it

1. Keep **ICU sick call** selected. Press **Read the note**, then **Confirm and recalculate**. Intensive Care drops to "4 of 5 needed", and the page recommends floating Ivan Petrov from Step-Down.
2. In the options below, press **Choose** for *Call in Arlo Finn*. It is refused: he has had 7 hours of rest and the minimum is 10. A safety rule cannot be overridden.
3. Type a reason of 10 characters or more in **Reason for overriding (required)**, then press **Choose** for *Float Farah Aziz*. Intensive Care goes to "5 of 5 needed", Step-Down goes from 4 nurses to 3, the house is "fully staffed", and the choice is in the decision log. Pressing **Approve** on the recommendation fills the gap the same way.
4. Press **Move the engine can run**, then **Read the note** and **Confirm and recalculate**. Floating Hana Sato to Med-Surg is tagged "Engine can run this", because it costs nothing extra and Step-Down keeps a spare nurse.
5. Press **Run the checks** to see each hand-written case behind the safety result. **Reset sample data** puts everything back.

## Why it is built this way

- **Rules decide, the model only reads.** A language model can turn the note into proposed changes, but it never picks who works. Code drops a change that names a unit or person the note does not mention, and nothing happens until you confirm. The same shift always gets the same answer.
- **There are two kinds of "no".** Skill sign-off, rest, the weekly hour cap and patient ratios protect patients and staff, so they cannot be overridden. Float rotation and orientation are policy, so a written reason is enough.
- **Automation has a stated limit.** A free move that leaves the sending unit with a spare nurse could run without a person. Moves into critical care and call-ins need the charge nurse. Agency spend needs a director.
- **Accepted decisions are replayed in order.** The server rebuilds the shift from the notes and decisions, and checks each decision again on the shift as it was then. A gap that is already filled cannot be filled twice.

## Technical details

TypeScript on [Bun](https://bun.sh), [Effect](https://effect.website) for the HTTP layer (checked requests, typed errors, model timeout), React for the page.

| File | What it does |
|---|---|
| `src/domain.ts` | Units, nurses and the invented shift |
| `src/engine.ts` | Required staff, options, safety and policy blocks, scoring, approval level, and the replay of accepted decisions |
| `src/note.ts` | Samples, rule-based note reader, model prompt, and the check applied to model output |
| `src/server.ts` | `/api/plan`, `/api/decide`, `/api/note`, `/api/eval`, `/health` |
| `src/evals.ts` | Hand-written decision and reader cases, plus a separate safety check over random shifts |
| `web/app.tsx` | The single-page UI |

The server keeps no visitor data. Each browser tab holds its own list of notes and decisions and sends it with every request, so visitors never see each other's changes. Reloading the page starts clean.

Units with the tightest ratio are filled first, and each gap takes the best allowed option. That is easy to explain and is not always the best overall plan. A nurse counts as staffing the unit as soon as the decision is accepted; the log shows how long they take to arrive.

The tests cover the safety and policy rules, both ways of filling a gap, filling a gap twice, the decision log, notes that deny a sick call, model output the note does not support, and a failing model service. The checks on the page run hand-written cases and generated shifts. They do not measure the live model or real outcomes.

Not included: sign-in, a database, a link to a real scheduling system, and any tuning of the ranking from past overrides. The approval levels are labels; the demo does not check who presses the button.

The live model is optional. Set `LLM_GATEWAY_URL` to an OpenAI-compatible service. Without it, or when it fails, the built-in rules read the note and the page says so.

Run it, then open http://localhost:8080:

```bash
bun install && bun run build && bun run start
```
