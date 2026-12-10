# Ad creative learning loop

An agent that gets better at writing ads by reading its own results. It writes three ads for a brand, the ads run, it works out what won and why, and proposes lessons. A person approves the lessons it may keep, and the next batch is written from them. You can see every step.

**Live demo:** https://ad-creative-learning-loop.demo.tanglement.ai

The brand is made up: a mineral sunscreen stick. The performance numbers come from a hidden simulator, so the loop has something real to learn from without a live ad account.

## Try it (about 3 minutes)

1. **Write a batch.** On *Paid social feed*, press *Write batch 1*. The plan (which kinds of hook to test) comes from code; the words come from the language model. Every line is checked against the brand facts on the left. A line with a made-up number, a banned claim, an exclamation mark or too many characters is rejected, and the card says why.
2. **Run it.** Press *Run it for a week*. Each ad gets impressions, purchases and cost per purchase.
3. **Learn.** Press *Fast: 3 rounds, approve all* to move on quickly. Lessons appear ("Use more: Proof hooks got 2x the purchase rate…"), each with how many ads it rests on. The chart shows the batch average climbing.
4. **Decide what it remembers.** Write another batch with lessons waiting, then approve one and reject another. Open the *Agent log* entry for the write step to see the exact prompt: only approved lessons are in it.
5. **Change channel.** *Short video* and *Email subject line* have different length limits and reward different hooks. The same loop learns a different playbook for each.

## Why it is built this way

| Choice | Why | What it costs |
|---|---|---|
| Code decides what to test; the model writes the words | Choosing the next test is a numbers problem a model can get wrong quietly; writing a good line is the part a model is good at | The plan is only as clever as the rule that makes it |
| Two slots exploit, one keeps exploring | An agent that only repeats its winner stops finding new winners | One ad in three is a deliberate long shot |
| A lesson needs 2+ ads on each side, a 1.2x lift, and every ad in the group on the same side of the median | One lucky ad should not become strategy | Early batches produce few lessons |
| Ads, not impressions, are the unit | Ads differ from each other much more than impressions within one ad; counting impressions makes everything look certain | Slower to reach a lesson |
| A person approves each lesson before it reaches the prompt | What an agent remembers shapes everything it writes later; a wrong lesson compounds | One click per lesson |
| Every line is checked against the brand facts before it runs | An ad with an invented rating or a banned claim is a real cost, not a style problem | Some good model lines are thrown away and replaced with a template line, labelled as such |
| Per-channel limits, metrics and lessons | A subject line, a video caption and a feed ad are different jobs | Three playbooks to watch instead of one |

## What I would change next

- Read real ad account data and the creative itself (first frames, captions), and score image and video as well as text.
- Store lessons in Postgres with who approved them and when, and let a lesson expire when newer data stops agreeing with it.
- Generate the visual too, from the same brand context, and test the pair.
- Run batches as background jobs so a long model call never blocks the page.

## Run it

```bash
npm ci
npm run build && npm start   # http://localhost:8080
npm test
npm run eval                 # batch 1 vs batch 5, with and without lessons, per channel
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to switch the model on. Without it the template writer runs and the page says so.

## Technical details

TypeScript, Node.js with Express, React, built with esbuild into one container.

| File | What it does |
|---|---|
| `src/brand.ts` | Brand context: facts, voice, quotes, banned claims, footage; channel limits |
| `src/variant.ts` | The check every line passes before it runs |
| `src/planner.ts` | Picks the hooks and footage for the next batch from approved lessons (exploit 2, explore 1); template writer used when the model is off or its line fails |
| `src/agent.ts` | The loop: plan, prompt, parse, check, run, learn, review; keeps the agent log |
| `src/learn.ts` | Turns results into lessons with their sample sizes; keeps a person's decision when the numbers refresh |
| `src/simulate.ts` | Hidden, seeded response model (hook, footage, citing the rating, length). The agent never reads it |
| `src/eval.ts` | Runs the loop five rounds per channel and compares batch 1 with batch 5 |

The simulator was written by the same person as the planner, so the eval proves the loop uses its lessons, not that the lessons would hold on real ads. Sessions are kept in memory per browser.
