# Eval report (offline, deterministic)

| check | result | floor |
|---|---|---|
| problems found vs key (recall) | 100% | 100% |
| problems found vs key (precision) | 100% | 100% |
| fixes proposed vs key | 100% | 80% |
| mutated environments labelled correctly | 100% | 100% |
| findings left after applying the plan | 0 | 0 |
| oversized change blocked | True | true |
| apply refused without approval | True | true |
| ungrounded model text rejected | True | true |

Decoys that must stay unflagged (patched, boundary, introduced later): none flagged.
