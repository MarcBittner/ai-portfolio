# Claims checked

- "Code decides and the model only writes." | src/helmdebug/engine.py:67 | read diagnose() and generate(); app run without reading the model text
- "The model's text is checked for numbers." | src/helmdebug/llm.py:60 | read grounded(); pytest passed
- "A reply stating a figure such as 99 that is not in the facts is replaced by a template." | src/helmdebug/llm.py:60 | the second reader sent 99 through a stand-in model: template shown
- "A log line alone is not confirmed." | src/helmdebug/engine.py:75 | pytest passed; eval case "log claims OOM, limit is fine" reads blocked
- "The patch is checked as text." | src/helmdebug/engine.py:102 | app run: patch validated
- "A change to the settings, if one is needed, and a table of 12 checks" | src/helmdebug/chart.py:136 | printed 12 rows
- "Eval: 19 labelled scenarios and 7 patch cases" | src/helmdebug/evaluate.py:15 | printed 19 and 7; Eval tab showed the same
- "Generate patch" | src/helmdebug/engine.py:102 | app run: healthy install showed no change
- "19 labelled scenarios and 7 patch cases" | src/helmdebug/evaluate.py:15 | printed 19 and 7
- "three sample customers are built in." | src/helmdebug/data.py:110 | app showed three

## Not run

- Nothing in Try it was skipped.

## Pictures

Pending: taken later by a script.
