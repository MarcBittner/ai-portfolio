# Claims

- "The model's column picks are checked." | app/services/mapping_validator.rb:12 | bin/rails test (invented and reused columns)
- "A bad line is set aside with its reason." | app/services/importer.rb:44 | local page: hotel feed rejected lines 4 to 7
- "The statement total has to be explained." | app/models/import.rb:10 | code read; local page: hotel reconciled
- "The finance note is checked for numbers." | app/services/finance_note.rb:40 | bin/rails test
- "The rules score 40 of 42 fields." | app/services/mapping_eval.rb:15 | bin/rails eval: total 40/42
- "Press **Run import**. On a fresh start, with the rules' mapping, you see 4 new bookings, 4 rejected of 8 lines, and totals that reconcile." | app/services/importer.rb:13 | local page: 4 new, 4 rejected of 8, difference 0.00
- "The digits in a model note are compared with the importer's figures, and an unknown figure such as 4999 brings back a fixed template." | app/services/finance_note.rb:41 | second reader tried inputs on a local copy

## Not run

- No live address is running, so the steps were run on a local copy without a model.
- The Docker image was not built.

## Pictures

Pending.

## Unsure

Nothing.
