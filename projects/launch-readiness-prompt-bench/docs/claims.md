# Claims

Paths are inside this project. "Run copy" is a copy of the project installed with `pip install -e ".[dev]"` on Python 3.13.

- "The three prompts are scored on the same labelled notes." | src/promptbench/data.py:5 | live: pressed Run all three prompts, 8 of 8 notes in each row
- "The limit: there are eight invented notes, so a single answer moves accuracy by more than ten points." | src/promptbench/data.py:5 | 1 of 8 is 12.5 points; live table showed 50, 63, 88 and 75
- "With the guards on, the benchmark and trace remove some personal data before the model call." | src/promptbench/engine.py:33 | live: guards on showed 0 notes with PII sent, the trace showed [email]
- "The limit: other names, lower-case names and phone numbers with dots pass, and the coach chat has no guards." | src/promptbench/policy.py:7 | run copy: "Jane Doe", "dana whitfield" and "415.555.0142" passed; the chat handler calls no policy function
- "If it finds none, the result shows as rejected." | src/promptbench/policy.py:32 | run copy and read: parse_label returns nothing for prose, the page shows rejected
- "The limit: it takes the first match, even inside another word, so "unready" reads as ready." | src/promptbench/policy.py:34 | run copy: check_output on "unready" gave ready
- "A trace step answered by the offline stand-in says so." | src/promptbench/engine.py:25 | run copy with no gateway: the trace step detail names the offline stand-in
- "The limit: the accuracy table counts stand-in answers like model answers." | web/src/App.tsx:33 | read the score function and the note under the table
- "The table now counts four notes as sent with personal data, and the gate fails." | web/src/App.tsx:43 | live: guards off showed 4 in each row and fail
- "A conversation can go over its token budget, which is why two tests fail." | src/promptbench/context.py:26 | pytest in the run copy: 2 failed (144 over 70, 116 over 60), 8 passed

## Not run

- Docker build: no Docker here.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.
