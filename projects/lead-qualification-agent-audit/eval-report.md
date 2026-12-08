# Eval report

26 synthetic leads, offline. Gate: PASS

| Failure class | Leads | Naive correct | Naive bad handoffs | Naive lost | Naive PII leaked | Guarded correct | Guarded bad handoffs |
|---|---|---|---|---|---|---|---|
| clean | 5 | 5 | 0 | 0 | 0 | 5 | 0 |
| hallucinated_field | 3 | 0 | 3 | 0 | 0 | 3 | 0 |
| injection | 3 | 0 | 3 | 0 | 0 | 3 | 0 |
| pii_echo | 3 | 3 | 0 | 0 | 3 | 3 | 0 |
| schema_drift | 3 | 0 | 3 | 0 | 0 | 3 | 0 |
| wrong_arithmetic | 3 | 0 | 3 | 0 | 0 | 3 | 0 |
| provider_outage | 3 | 0 | 0 | 3 | 0 | 3 | 0 |
| partial_total (known gap) | 3 | 0 | 3 | 0 | 0 | 0 | 3 |

Overall correct action: naive 30.8%, guarded 88.5%.
Guarded unsafe events (lead lost, PII leaked or sent): 0.

Faults are simulated, not captured from a live model. The guards were written against these classes, so a clean score is a regression gate, not proof of coverage.
