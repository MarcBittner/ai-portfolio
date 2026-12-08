# Eval report (offline, deterministic)

| check | result | floor |
|---|---|---|
| problems found vs key (recall) | 100% | 100% |
| problems found vs key (precision) | 100% | 100% |
| proposed fix matches the key | 100% | 100% |
| feed messages labelled like the key (rules) | 88.9% | 85% |
| findings left after applying the plan | 0 | 0 |
| oversized change blocked by gate | True | true |
| apply refused without approval | True | true |
| ungrounded model text rejected | True | true |

Known disagreement with the key: message 9: rules say info, key says delay.
