# Claims

- "A reply is checked before it is used." | src/batch_review/guardrails.py:40 | flaky run: 5 bad outputs rejected; guardrails off skips the check, which the page's box allows
- "It must be readable JSON with a known label, and a positive label must come with a quote found in the document." | src/batch_review/guardrails.py:49 | eval, flaky with guardrails on: 0 ungrounded quotes accepted
- "Positive model labels get a second opinion." | src/batch_review/pipeline.py:104 | live demo trace of DOC-001: second opinion says hot, kept hot, flagged
- "A failed model has a fallback." | src/batch_review/pipeline.py:77 | outage run on the live demo: 44 failovers, 44 committed
- "The first model is tried twice, then the second model twice, then keyword rules, and a label chosen from the rules goes to review." | src/batch_review/pipeline.py:164 | read in code, outage run shows retries and failovers
- "Finished work is remembered." | src/batch_review/pipeline.py:181 | live demo: crash after 20, resume skips 20; run again skips 44
- "46 documents are handled: 44 get a label and 2 empty scans become dead letters." | src/batch_review/corpus.py:100 | live demo, Run the batch
- "The run skips the 20 finished documents and ends with the same labels as an unbroken run." | src/batch_review/pipeline.py:189 | live demo counters after resume equal those of the first run
- "sends five short documents to a real model" | src/batch_review/corpus.py:105 | live demo: 5 processed
- "scores the labels against the known answers for three provider health levels." | src/batch_review/evaluate.py:54 | live demo, Eval: three levels, guardrails on and off
- "Long documents are split only at blank lines, aiming at 600 characters, so one long paragraph stays whole. The most serious label found wins." | src/batch_review/pipeline.py:25 | read in code
- "It reads the flaky level with guardrails on: accuracy at least 0.88, hot document recall at least 0.95 and no positive label accepted with a quote that is missing from its document." | src/batch_review/evaluate.py:11 | python -m batch_review.evaluate

## Not run

Nothing: the Try it steps were walked on the live demo, the commands in a new virtual environment.

## Pictures

Pending.

## Unsure

Nothing kept.
