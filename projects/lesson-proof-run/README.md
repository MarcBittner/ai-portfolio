# lesson-proof-run

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://lesson-proof-run-demo.tanglement.dev

![main screen](docs/screenshot.png)

A company that has software write a new maths lesson for every child, every day, has a problem: nobody has read the lesson before the child sees it. This demo works out every number in a lesson again with code, marks the lines that are wrong, has only those lines rewritten, and makes sure each child has a correct lesson before their start time. The 40 children, their lessons and the mistakes in them are invented and stored as files; the checks, the run and the failures are real.

## Try it

1. Press **Prepare tomorrow's lessons**. In about 20 seconds the rows fill in, the child who starts first on top. 39 lessons end as *ready*. Child 35 ends as *needs a person*, because the rules cannot read "twice as many"; until someone reads it, that child has a reserve lesson.
2. Open **Child 07**. The voice says forty-six and the screen says 6 × 8 = 48. You see the one line that was written again and the second proof of the whole lesson.
3. Press **Start again**, then **Kill the worker** at about half. A worker with a new process number carries on, and *Finished steps run twice* stays 0. Under **What this run did** you see how many calls in flight had to be sent again.
4. Press **Reset sample data**, then **Writer goes down**. The night starts and every call is refused. When the clock passes 6:30, after about 30 seconds, the lessons due at 7:00 change to *reserve lesson*. The others keep trying until 30 minutes before their own start.
5. Press **Publish without proof** to read three refusals from the database. Then press **Check this lesson** on the example, or paste a lesson of your own. Nothing you paste is stored.

The **3-minute tour** button walks the same path.

## Why it is built this way

- **Code checks the maths, not a second model.** Arithmetic has one exact answer. Exact fractions give it the same way every time, with no call to pay for. What the rules cannot read is marked *not checked* and goes to a person. It never counts as a pass.
- **The database holds the publish rule.** A trigger refuses `published` unless a passed proof exists for the hash of that exact text. A mistake in the application cannot get around it.
- **The whole lesson is proved again after each repair.** A repaired line can break another one, and one stored repair in the sample does. After two tries the child gets a reserve lesson.
- **The maths is shared, the theme is not.** A lesson is a proved core plus a theme layer that may not change a number. The 40 lessons need 20 cores, so 20 core calls are saved. The page counts this from the call ledger.

## Technical details

- TypeScript, Next.js (App Router), React, Tailwind, Bun and PostgreSQL. Migrations are plain SQL in `supabase/migrations/`, with row level security on.
- `src/proof/` is the parser, the evaluator on BigInt fractions, and the rules. `src/pipeline/` holds the steps as plain functions and the queue, which takes rows with `FOR UPDATE SKIP LOCKED` and a lease.
- `src/trigger/` holds Trigger.dev tasks that call the same step functions; they are type-checked but not deployed here. The demo runs those functions with a small worker on Postgres, because everything has to fit in one container.
- On your own files: `bun run lesson-proof check lessons/ --fail-on wrong` prints a JSON report and exits with 1 when a line is wrong. `bun run lesson-proof compare before/ after/` counts the wrong lines of two folders by kind of mistake.
- To use the rule in your own database, copy `supabase/migrations/20260105090100_proof_and_publish_rule.sql`. Its first lines say what it expects.
- `bun run eval` checks 240 labelled lines, half of them wrong, written before the checker. On the 60 lines kept aside until the end: **2 of 30 wrong lines were passed**, 3 of 30 right lines were stopped, and 17 of 60 were not checked. On the 180 lines the rules were built on: 0, 0 and 34. The misses are described in [docs/QUESTIONS.md](docs/QUESTIONS.md) and were not fixed afterwards.
- Tests: each planted mistake with its exact reason, random expressions printed and read back, hostile input, two workers on real Postgres, expired leases, a real SIGKILL in the middle of a night, a whole night without a writer, and the refusals of the database.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible address and turns on **Write a new one now**. Without it the button is off and says so.
- Not included: video or voice files, sign-in, a judgement of the teaching itself, and a screen for the person who reads the unchecked lines. Visitors share one run, and a restart puts the sample data back.

```sh
docker build -t lesson-proof-run . && docker run -p 8080:8080 lesson-proof-run
```
