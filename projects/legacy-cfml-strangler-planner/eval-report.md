# Eval report

Regenerate with `./run.sh eval`.

| class | TP | FP | FN | precision | recall |
|---|---|---|---|---|---|
| finding:sensitive-in-log | 1 | 0 | 0 | 1.00 | 1.00 |
| finding:sql-injection | 4 | 0 | 0 | 1.00 | 1.00 |
| finding:stored-proc | 1 | 0 | 0 | 1.00 | 1.00 |
| finding:tsql-construct | 5 | 0 | 0 | 1.00 | 1.00 |
| data class:PCI | 2 | 0 | 0 | 1.00 | 1.00 |
| data class:PHI | 4 | 0 | 0 | 1.00 | 1.00 |
| data class:PII | 2 | 0 | 0 | 1.00 | 1.00 |

Model-draft check: 8 of 8 fixed drafts handled correctly (good ones kept, unsafe ones rejected for the stated reason).
Result: PASS over 13 labelled snippets.
