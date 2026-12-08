# Eval report

Seeds [7, 11, 23], mean over ledgers of about 6,300 lines. Costs use an illustrative price table.

| strategy | precision | recall | F1 | USD | USD per true | agents | seconds |
|---|---|---|---|---|---|---|---|
| One large agent per ledger slice | 0.906 | 0.488 | 0.634 | 0.9693 | 0.0151 | 127.0 | 18.0 |
| Swarm of small agents, any flag counts | 0.3003 | 0.521 | 0.3807 | 0.219 | 0.0032 | 381.0 | 18.0 |
| Shard by employee, 3 small agents vote (2 of 3) | 0.9327 | 0.723 | 0.8133 | 0.22 | 0.0023 | 363.0 | 18.4 |
| Shard by employee, small agents, early stop, large verifier | 0.9337 | 0.957 | 0.945 | 0.79 | 0.0063 | 725.6667 | 36.6667 |

Gate:

- routed_f1_beats_naive: pass
- routed_f1_beats_single: pass
- routed_recall_at_least_90: pass
- routed_precision_at_least_90: pass
- routed_cheaper_than_single: pass

