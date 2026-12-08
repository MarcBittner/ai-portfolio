# reasoning-step-tutor

A small tutoring product, built as one thin slice from database to screen. A student writes a worked solution to an algebra problem, one line per step. The app finds the first line where the reasoning went wrong, names the misconception, and asks one guiding question instead of giving the answer. Mastery per skill moves with every check, and a teacher can see the whole class.

**Live:** https://reasoning-step-tutor.demo.tanglement.ai

All learners and data are synthetic.

## What it shows

- **Code checks the maths; the model only teaches.** Every line is parsed and compared exactly (fractions, no rounding). The model never decides whether a step is right.
- **It names the mistake, not just "wrong".** From the line before and the line written, code tests known slips: multiplying into only part of a bracket, moving a term without flipping its sign, dividing only some terms, changing one side only.
- **The model's hint is checked before a student sees it.** It must be a question, short, and must not contain the final answer or the corrected line. If it fails, or no model answers, a built-in question is shown and the page says so. The page also says which model tier wrote a shown hint.
- **Progress comes from an event log.** Each check appends an event. Two consumers (mastery, class board) read the log with their own offsets and can be rebuilt by replaying it. The teacher view has a button that does exactly that and confirms the result is identical.
- **Roles are enforced on the server.** Students can check work and see their own mastery; teachers see the class and the log. A student calling a teacher endpoint gets a 403, and the page shows it.
- **You can see what a request did.** Each check returns its spans and event offset; `/metrics` serves Prometheus-format counters and latency buckets.

## Try it (about three minutes)

1. Press **Sign in as student** (name Ana).
2. Keep the first problem, press **Slip: 3 times the bracket, second term forgotten**, then **Check my steps**. Line 1 is flagged as a partial distribution, the model's question appears with its tier label, and the later lines are marked as carrying the slip.
3. Press **Correct worked solution**, then Check. It is solved, mastery rises, and the page suggests the problem for your weakest skill.
4. Try the slip samples on other problems: sign slips, one-sided changes, partial division.
5. Type your own lines, including a broken one such as `3x - 7 =`.
6. Press **Sign in as teacher**, **Class board**, then **Rebuild from event log** (replayed, identical). Press **Call teacher endpoint as a student** to see the 403.

## Run it

```bash
pip install -e ".[dev]"
PYTHONPATH=src uvicorn tutor.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to let the model write the hints; without it the built-in questions are used.

## Technical details

- **Stack.** Python 3.11, FastAPI, SQLite (stdlib), one static page. Container is non-root, listens on `$PORT`, `GET /health`, 256 MB.
- **Layout.** `expr.py` (parser to exact linear forms), `checker.py` (step verification and misconception diagnosis), `hints.py` (prompt, leak check, fallbacks), `store.py` (migrations, event log, consumers), `auth.py` (signed tokens, role table), `obs.py` (spans, metrics), `api.py`, `problems.py`.
- **Checker.** Each side of an equation becomes `a*x + b` with `Fraction` coefficients, so only one-variable linear equations are in scope. A line is correct when its solution set equals the previous line's. For a wrong line, a list of candidate slips is generated from the previous line (a bracket parsed with the first-term-only bug, each term move without the sign flip, each division with one term left alone) and the first that reproduces the written line names the slip. When none does, one-sided change is reported if only one side differs, otherwise an arithmetic slip. Diagnosis is a heuristic: a student line can match a slip by coincidence.
- **Hint check.** Rejects empty text, text without a question mark, over 320 characters or 4 sentences, `x = <answer>`, "the answer/solution ... <answer>", and "the correct line / should be / the answer is". It cannot catch every leak; the built-in template is the safe fallback.
- **Event log.** Table `events` with an autoincrement offset; table `consumers` holds each consumer's next offset. `drain()` applies each event once per consumer and advances the offset in the same transaction. It is Kafka-shaped but runs in one process on SQLite; there is no broker, partitioning or concurrent consumer.
- **Mastery.** Score per skill starts at 0.5; solving a problem closes 15% of the gap to 1 for each skill it uses, a slip multiplies the score by 0.8 down. It is a simple running estimate, not a calibrated learner model.
- **Migrations.** Three versioned steps recorded in `schema_version`; running them again does nothing.
- **Auth.** Demo sign-in with no password: the server signs `role.name` with HMAC-SHA256 using a per-process secret (`TUTOR_SECRET` to pin it). Anyone can choose the teacher role, so this shows the enforcement path, not identity.
- **Observability.** Spans are plain records (name, start, duration) shaped like OpenTelemetry spans, not exported to a collector. Counters and a latency histogram per route are in `/metrics`.
- **State.** In memory; restarting the container resets the class and event log to the seeded three learners.
