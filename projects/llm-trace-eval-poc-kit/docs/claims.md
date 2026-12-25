# Claims checked for the README

- "Code decides, the model comments." | src/poc_kit/llm.py:84 | ran gate CLI and tests with no gateway: same scores; on the live page only the summary and second opinion name a model tier
- "Overall the pass rate goes from 80.0% to 90.0%." | src/poc_kit/evaluate.py:80 | live page, button 1
- "Some invented figures are caught." | src/poc_kit/llm.py:91 | live sheet showed "model text rejected (figures not in the computed table: 0, 22, 6, 759, 97)" and the template
- "The limit: a known number in the wrong place gets through, and so does a number written as a word." | src/poc_kit/llm.py:73 | read _numbers() and narrate()
- "The rule judge is measured against human labels." | src/poc_kit/evaluate.py:50 | live page table: flag/bad 20, flag/ok 6, pass/bad 5, pass/ok 209
- "On the 240 sample traces its kappa, an agreement score, is 0.759, and the gate blocks below 0.6." | src/poc_kit/evaluate.py:10 | live page and python -m poc_kit gate
- "It raises 6 false alarms and misses 5 bad answers." | src/poc_kit/evaluate.py:56 | live page table
- "A change is judged slice by slice." | src/poc_kit/evaluate.py:111 | live button 4 and python -m poc_kit gate --candidate v3
- "v3 loses under 5 points of pass rate overall, yet refunds fall from 65% to 40%, and the gate blocks it." | src/poc_kit/evaluate.py:113 | gate CLI: v3 pass rate 76.2% vs v1 80.0%, refunds 0.65 -> 0.4
- "Saved test cases are seen by each visitor of the same server." | src/poc_kit/api.py:65 | one shared SQLite store, read the routes
- "Other wording gets through: \"We issued your refund of five dollars\" with no tool call passed." | src/poc_kit/judge.py:11 | POST /api/upload with that answer and no spans: pass rate 1.0
- "Data: latencies and token counts are invented, not measured." | src/poc_kit/data.py:1 | read the generator
- "Gate: blocks when a slice's pass rate drops more than 5 points, overall p95 latency grows more than 25%, or kappa, rounded to three places, is under 0.6." | src/poc_kit/evaluate.py:14 | read gate(); pytest -q

## Not run
- The model features against a local gateway: walked on the live demo only.
- Download as Markdown: link seen, file not opened.

## Pictures
- pending

## Unsure
- none
