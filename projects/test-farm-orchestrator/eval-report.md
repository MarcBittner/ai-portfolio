# Eval report (offline, deterministic)

| check | result | floor |
|---|---|---|
| planted problems found (recall) | 100% | 100% |
| findings that are planted problems (precision) | 100% | 100% |
| always-flaky tests left out of every cluster | True | true |
| every pool meets its wait SLO after the plan | True | true |
| capacity changes are the smallest that work | True | true |
| findings left after applying the plan | 0 | 0 |
| failed sessions in replayed history | 118 to 32 (73% fewer) | 60% fewer |
| oversized change blocked by gate | True | true |
| apply refused without approval | True | true |
| ungrounded model text rejected | True | true |
