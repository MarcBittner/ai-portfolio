# Eval: minutes extraction

5 meetings, 15 gold action items, 6 gold decisions. Synthetic transcripts with a hand-written answer key, including phrasings the extractor is known to miss.

| metric | value | gate | pass |
|---|---|---|---|
| item_precision | 1.0 | >= 0.95 | yes |
| item_recall | 0.867 | >= 0.8 | yes |
| owner_accuracy | 1.0 | >= 0.95 | yes |
| due_accuracy | 1.0 | >= 0.95 | yes |
| decision_precision | 0.857 | >= 0.8 | yes |
| decision_recall | 1.0 | >= 1.0 | yes |
| guard_accuracy | 1.0 | >= 1.0 | yes |

| meeting | gold | found | hits | missed lines | extra lines |
|---|---|---|---|---|---|
| Board meeting, Q4 | 4 | 4 | 4 | - | - |
| Governance committee (confidential) | 2 | 2 | 2 | - | - |
| Finance committee | 3 | 2 | 2 | [7] | - |
| Trustees meeting | 3 | 3 | 3 | - | - |
| Fundraising committee | 3 | 2 | 2 | [2] | - |
