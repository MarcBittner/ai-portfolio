# Brief to Board

Paste a product brief and get a planning board: goals, audience, ideas, risks, open questions and next steps, each as a sticky note.

**Live demo:** https://brief-to-board-assistant.demo.tanglement.ai

An AI canvas assistant is easy to prototype and hard to rely on. This demo shows the parts that make it something a team can ship every week:

- **Every note shows its source.** Click "line 6" on a note to see the sentence it came from. A model note whose words or numbers are not in that sentence is thrown out and listed.
- **A thin brief is called out.** If there is no goal, audience, risk or next step, the board says so instead of filling the gap with invented content.
- **Planted instructions are blocked.** A line such as "ignore all previous instructions" never reaches the model.
- **Changes are gated.** A new version of the organizer ships only if no column gets worse on a labelled test set.
- **Each board has a price.** Tokens and cost per board and per 1,000 boards, for a small and a large model.

## Try it (about three minutes)

1. Open the live demo. The activation brief is already on the board.
2. Press **Build with live model**. The free model is small and can take up to a minute; open the rejected rows to see what code refused.
3. Pick **Vague brief**, then **Brief with a planted instruction**.
4. Under **Should this change ship?**, compare v2 (ships) with v3 (blocked, because it stops finding risks).
5. Move a note to another column and watch the correction count.

## Run it

```bash
npm ci
npm test
npm run eval          # per-column scores and the ship / block decision
npm run build && npm start
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable the live model. Without it the rules organizer builds the board.

## Technical details

TypeScript throughout: a Node HTTP server with no runtime dependencies and a React front end bundled with esbuild.

| File | What it does |
|---|---|
| `src/board.ts` | Splits the brief, blocks instruction-like lines, sorts lines with the rules organizer, validates model rows, reports gaps |
| `src/model.ts` | One call to an OpenAI-compatible gateway; the model only labels and shortens numbered lines |
| `src/cost.ts` | Cost per board from reported or estimated tokens and an editable price table |
| `src/evals.ts` | 36 labelled lines, per-column recall and precision, the release gate |
| `src/app.ts` | HTTP API, fallback to rules when the model fails, counters |

**Why the model does so little.** It returns `number|LABEL|note` rows. Code checks that the number exists and that the note is supported by that line (at least 60% of its words, and no new numbers). Anything else falls back to the rules note, so a board is always complete and a bad answer is visible.

**What the scores mean.** The gate scores the rules organizer because it is repeatable and costs nothing to run on each change. Its cue lists and the 36 lines were written together, so the numbers guard against regressions; they do not measure accuracy on unseen briefs. Scoring the live model would need a separate held-out set.

**Cost.** Prices in `src/cost.ts` are assumptions to be replaced with contract prices. Token counts are estimated at four characters per token when the endpoint reports none.

**Limits.** Boards and counters are in memory and reset on restart. Only the first 14 lines of a brief are used. The injection filter is a short pattern list, backed by the grounding check, and is not a complete defense.
