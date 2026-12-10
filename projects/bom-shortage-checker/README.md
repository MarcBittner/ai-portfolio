# BOM shortage checker

Can we build 500 of these boards, and if not, what is stopping us?

Paste an electronics bill of materials the way people actually type it. Each line is matched to a part, stock is added up across suppliers, and the page shows what is short, which substitutes are safe to drop in, and which are not and why.

**Live:** https://bom-shortage-checker.demo.tanglement.ai

![The checker after one model suggestion](docs/screenshot.png)

All parts, makers and suppliers are invented.

## Try it (about 3 minutes)

1. The page opens on a sample board already checked: 180 of 500 can be built, three parts are short.
2. **J1** is written as "the usb type c socket for charging". Press *Ask the model*, then *Confirm*.
3. **C7** is a part number one character off two real ones with different voltage ratings. The checker will not guess; pick one.
4. Under *What stops the build*, press *Try anyway* on the 6.3 V capacitor. It is refused.
5. Press *Approve* on the three drop-in substitutes. The build goes to 500 of 500 and each approval is recorded as an event.

## Why it is built this way

- **A wrong match is worse than no match.** A wrong part ends up soldered to 500 boards. Anything uncertain goes to a person.
- **The model only picks from a short list.** Code builds the list, then checks the pick against the voltage, package and value written on the line. A failed check discards it. A passing one still needs a click.
- **Code decides what can be substituted.** Footprint, pinout, ratings and lifecycle are rules with tests, not a prompt.
- **Stock is only counted once.** Two lines that use the same part share its stock.
- **It works without the model.** If the model is busy or down, the page says so and you pick by hand.

## Run it

```bash
docker build -t bom-shortage-checker .
docker run -p 8080:8080 bom-shortage-checker
```

Open http://localhost:8080. Add `-e LLM_GATEWAY_URL=<url>` for any OpenAI-compatible endpoint to enable the model button.

## Technical details

| Layer | What is used |
|---|---|
| Web | React, Material UI, TypeScript |
| API | NestJS, GraphQL (schema first, `src/schema.ts`) at `/graphql` |
| Data | PostgreSQL through Knex: `parts`, `offers`, `substitutions`, `outbox` |
| Events | Transactional outbox: the approval and its event commit together. No message broker runs in this demo. |
| Model | One short chat completion per click; the reply is a single letter |
| CI | Typecheck, tests and build in GitHub Actions |

| File | What it holds |
|---|---|
| `src/match.ts` | BOM parsing and the matching rules: part number, supplier code, packaging suffix, parsed description |
| `src/plan.ts` | Demand per part, stock allocation, shortage flags, substitution rules |
| `src/model.ts` | The model call and the checks on its answer |
| `src/service.ts` | Approvals, sessions, the outbox |
| `src/eval.ts` | 21 hand-labelled lines, including ones that must not be matched |

```bash
npm ci
npm test       # rules, allocation, substitution refusals, model-answer handling
npm run eval   # per-kind matching results
```

The container runs its own PostgreSQL in `/tmp` and reseeds on every start; set `DATABASE_URL` to use another server. Approvals are kept per browser session.

Limits: the catalog is small and hand-written, the description parser covers the part families in it, and the evaluation set shows the rules behave as intended rather than how they would do on a real company's BOMs.
