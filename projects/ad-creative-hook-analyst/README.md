# Ad creative hook analyst

Which opening lines are making your ads money? This agent reads each ad's first line, tags the kind of hook it uses, works out which hooks are winning, and proposes rules for the team playbook that a person approves or rejects.

**Live demo:** https://ad-creative-hook-analyst.demo.tanglement.ai

The data is 38 synthetic ads for a made-up drink brand.

## Try it (about 3 minutes)

1. **What is winning.** The table is already filled in. Click a hook to see its ads and the words that earned the tag.
2. **Ask why.** Press *Explain the winners*. Then press *Try to slip in a made-up number* and watch the check block it.
3. **Check a new line.** Type an opening line and see its hook type and how ads like it have done.
4. **Playbook.** Approve a rule. Press *Explain the winners* again: approved rules go to the model with the data.
5. **Tagger scores.** Per hook type: right, wrong, and left unclear.

## Why it is built this way

| Choice | Why | What it costs |
|---|---|---|
| Rules tag first, the model only gets what rules cannot | Free, instant, and the same answer every time | Rules miss unusual phrasing |
| Code computes the verdicts and writes the summary; the model only adds why and what to try | A wrong number in a budget call is expensive | The model's text is thrown away when it fails the check |
| Resample whole ads, not impressions | Ads differ from each other far more than impressions within one ad, so impression-level tests look far too sure | Wider ranges, more "no clear difference" |
| Say "not enough data" under 4 ads or $2,000 | Two lucky ads should not set strategy | New hook types need a deliberate test |
| A person approves every playbook rule | An agent's memory shapes everything it says later | One click per rule |

## What I would change next

- Read real ad accounts and the video itself (first frames, captions), not just the opening line.
- Put the playbook in Postgres with who approved what and when. Today it lives in memory, per browser session.
- Compare within platform and audience, so a hook does not win only because it ran where ads are cheap.
- Label a few hundred real lines and score the rules and the model separately.

## Run it

```bash
npm ci
npm run build && npm start   # http://localhost:8080
npm test
npm run eval
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to switch the model on. Without it everything still works and the text is written by code.

## Technical details

TypeScript, Node.js with Express, GraphQL (`graphql-http`), React, built with esbuild into one container.

| File | What it does |
|---|---|
| `src/tagger.ts` | Ordered rules, then a model fallback whose answer must be exactly one known hook type |
| `src/stats.ts` | Return on ad spend per hook and a seeded bootstrap 90% range of its lead over all other ads |
| `src/explain.ts` | Summary from code plus model advice; the advice is rejected if it states a number not in the table or calls a non-winner a winner |
| `src/playbook.ts` | Proposed rules and per-session approvals |
| `src/schema.ts` | GraphQL schema and resolvers |
| `src/evalset.ts` | 24 labelled lines for the regression gate |

The eval lines were written by the same author as the rules, so the scores catch regressions; they do not measure accuracy on real ads. The check on model text covers numbers and a few "winner" phrasings, not every possible false claim.
