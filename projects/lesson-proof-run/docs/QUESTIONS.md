# Five questions, answered from the code

## 1. Would a second model not be the simpler checker?

A second model can make the same slip as the first and agree with it. A product or a fraction has one exact answer, so code works it out: no call, no cost per line, the same result each time. `src/proof/expr.ts` reads the expression, `src/proof/fraction.ts` calculates with whole-number fractions, and nothing is rounded.

A model still has a place for tone and for stories the rules cannot read. This demo has no such step. Those lines are marked *not checked* and the lesson goes to a person (`src/proof/story.ts`, Child 35).

## 2. How much of a lesson does it really cover?

Equations, spoken numbers, choices, answers, hints, worked steps, units and grade limits (`src/proof/lines.ts`, `src/proof/limits.ts`). It reads common one-step and two-step stories. It does not judge whether an explanation teaches well. Every opened lesson shows first how many of its lines were not checked.

It is not perfect. On 60 labelled lines kept aside until the rules were finished (`eval/lines.csv`, `bun run eval`):

- 2 of 30 wrong lines were passed. One theme rewrite asked for cm² where the original asked for m². One spoken sentence said "0.63 is bigger than seven tenths" beside a screen that said the opposite: the numbers agree, the comparison does not.
- 3 of 30 right lines were stopped: a ratio story, a division told in another word order, and a percent worked out in parts by the voice.
- 17 of 60 were not checked, and 8 of those were wrong. A person would have to catch them.

The rules were not changed after that look. The next step is to fix these cases and write new lines to keep aside.

## 3. The provider is down for the whole night. What does a child see at 7:00?

A reserve lesson for the same skill and grade, proved like any other. After five refusals in a row the run stops asking and sends one call every 20 minutes of clock time (`src/pipeline/queue.ts`). Thirty minutes before each start, a lesson that is not ready is replaced (`src/pipeline/steps.ts`). `tests/writer-down.test.ts` runs a night without any writer: 40 reserve lessons, each with its own proof, all in time.

## 4. After a crash, what is paid for a second time?

No finished step. Each result is stored under a key made from the lesson, the step and the hash of its input, and a stored result is used instead of a new call. A call that was in flight when the process died has no stored result, so it is sent again. With four slots that is at most four per kill. The call ledger counts both numbers and the page shows them (`supabase/migrations/20260105090300_run.sql`, `tests/failures.test.ts`).

## 5. We already have a job service. Why is there a worker in here?

Only because the demo has to run in one container. Do not take it over. The steps in `src/pipeline/steps.ts` are plain functions, and `src/trigger/lessons.ts` calls the same ones as tasks of a job service. Those tasks are type-checked but were never deployed. The parts worth keeping are the proof in `src/proof/` and the rule in `supabase/migrations/20260105090100_proof_and_publish_rule.sql`.
