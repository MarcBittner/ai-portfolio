# Repair parts shortage desk

A fleet repair queue stalls on parts, not on labor. Paste the parts lines for a queue of repair orders the way technicians type them; each line is matched to a catalog part, stock is added up across suppliers, and the page shows how many vehicles can go back on the road today, which parts hold the rest, and which substitutes are safe to approve.

**Live:** https://repair-parts-shortage-desk.demo.tanglement.ai

All parts, makers, suppliers and vehicles are invented.

## Try it (about 3 minutes)

1. The page opens on a sample queue already checked: 12 of 40 vehicles can be completed, three parts are short.
2. **PADS-X** is written as "the pads for the big vans". Press *Ask the model*, then *Confirm* if its pick survives the checks.
3. **BAT-X** is a battery number one character off two real ones with different chemistry. The desk will not guess; pick one.
4. Under *What holds vehicles in the shop*, press *Try anyway* on the AGM battery or the economy brake pads. Both are refused with a reason.
5. Press *Approve* on the three drop-in substitutes. The queue goes to 40 of 40 and each approval is written as an event.

## Why this fits a fleet repair-orchestration role

- **The queue, not the part, is the unit.** One shortage holds many repair orders. The plan counts demand across every order and draws each supplier's stock down once, so two lines for the same part cannot both claim it.
- **A wrong part costs a second repair.** A pad set for the wrong van or a battery under the cold-start rating is worse than a delay, so anything uncertain goes to a person.
- **The model only picks from a short list.** Code builds the list, then checks the pick against the fit, size, rating and grade written on the line. A failed check discards it. A passing one still needs a click.
- **Code decides what can be substituted.** Platform fit, rating, grade, chemistry and superseded part numbers are rules with tests, not a prompt.
- **Decisions leave an event.** The approval and its event commit in one Postgres transaction (outbox), the integration pattern a repair platform needs between parts, scheduling and customer updates.
- **It works without the model.** If the model is busy or down, the page says so and you pick by hand.

## Run it

```bash
docker build -t repair-parts-shortage-desk .
docker run -p 8080:8080 repair-parts-shortage-desk
```

Open http://localhost:8080. Add `-e LLM_GATEWAY_URL=<url>` for any OpenAI-compatible endpoint to enable the model button.

## Technical details

| Layer | What is used |
|---|---|
| Web | React, Material UI, TypeScript |
| API | NestJS, GraphQL (schema first, `src/schema.ts`) at `/graphql`, plus a REST `/health` |
| Data | PostgreSQL through Knex: `parts`, `offers`, `substitutions`, `outbox` |
| Events | Transactional outbox: the approval and its event commit together. No message broker runs in this demo. |
| Model | One short chat completion per click; the reply is a single letter |
| CI | Typecheck, tests and build run in the image build |

| File | What it holds |
|---|---|
| `src/match.ts` | Order-line parsing and the matching rules: part number, supplier code, pack suffix, parsed description |
| `src/plan.ts` | Demand per part, stock allocation, shortage flags, substitution rules |
| `src/model.ts` | The model call and the checks on its answer |
| `src/service.ts` | Approvals, sessions, the outbox |
| `src/eval.ts` | 22 hand-labelled lines, including ones that must not be matched |

```bash
npm ci
npm test       # rules, allocation, substitution refusals, model-answer handling
npm run eval   # per-kind matching results
```

The container runs its own PostgreSQL in `/tmp` and reseeds on every start; set `DATABASE_URL` to use another server. Approvals are kept per browser session.

Limits: the catalog is small and hand-written, the description parser covers the part families in it, and the evaluation set shows the rules behave as intended rather than how they would do on a real fleet's parts lists.
