# Claims

- "Code reads, matches and prices the lines." | src/fastener/matcher.py:58 | code-only analyze of the three samples gave totals 1030.33, 260.08 and 651.45
- "The quote goes from $260.08 to $272.08, and Audit log records the override." | src/fastener/quote.py:14 | chose the first nut for "300 M8 nuts" in Chromium: total went from $260.08 to $272.08
- "The limit: unread words are ignored, so "500 M8x40 titanium hex bolt zinc" matches a part that is not titanium." | src/fastener/parser.py:51 | match_line("500 M8x40 titanium hex bolt zinc") matched HHCS-M8x1.25-40-8.8-ZN
- "A line is matched when one part fits what the rules read." | src/fastener/matcher.py:79 | ran the samples and the eval; "300 M8 nuts" with two parts stayed ambiguous
- "A model suggestion is not applied." | src/fastener/pipeline.py:57 | simulated and code runs: the SKU column changed only after Approve
- "The limit: there is no sign-in, and a direct API call can name any catalog part." | src/fastener/api.py:61 | read override(): only catalog membership is checked
- "Some wrong model text is caught." | src/fastener/verify.py:18 | Simulate a wrong model answer: note rejected, $321.05 against 272.08
- "The limit: a figure in words, or a lower-case id, small count or misplaced right figure can pass." | src/fastener/verify.py:18 | read check_narration(): only digit runs, compared with all computed values
- "Listed request words are refused before the model." | src/fastener/guard.py:16 | Refusal RFQ: line 3 refused
- "The limit: "for aircraft use", another spelling, or a word past character 200 of a line is not caught." | src/fastener/guard.py:16 | match_line("500 M8x40 hex bolt zinc for aircraft use") matched
- "Catalog: 106 invented parts." | src/fastener/catalog.py:33 | len(CATALOG) printed 106
- "The first 12 non-empty lines are read, each cut at 200 characters." | src/fastener/pipeline.py:11 | read build_rows()
- "With + free LLM, an analysis makes at most one cover note call and one pick call, for up to 2 ambiguous lines." | src/fastener/pipeline.py:12 | read analyze()
- "Eval: 48 labelled lines." | src/fastener/evaluate.py:35 | python -m fastener.evaluate printed 48 cases
- "The gate also needs the exact part on matched lines, 7 planted errors in model text caught, no false alarm on 5 correct texts, and no wrong part on 4 extra test phrasings." | src/fastener/evaluate.py:11 | the run printed 7 of 7, 0 of 5, 4 sent to review

- "With + free LLM, up to 2 ambiguous lines and their first candidates go to the model." | src/fastener/pipeline.py:20 | read _suggest_all() and _narrate()
- "Request size: up to 4000 characters." | src/fastener/api.py:25 | second reader: a longer text returned 422

## Not run

- The live address is refused by this session's network. Try it was done in Chromium against a local build of the same code, with a gateway address that does not answer so that the model switch was enabled.
- The Dockerfile was not built. No real model gateway was run.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

- The live address comes from scripts/live-urls.json and was not opened.
