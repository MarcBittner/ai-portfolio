# Offline eval

| kind | cases | diagnosis | fix verified | naive fix rejected |
|---|---|---|---|---|
| healthy | 6 | 1.00 | 1.00 | 1.00 |
| post_filter_starvation | 6 | 1.00 | 1.00 | 1.00 |
| metric_mismatch | 6 | 0.83 | 0.83 | 1.00 |
| fts_tokenizer | 6 | 1.00 | 1.00 | 1.00 |
| overfetch_payload | 6 | 1.00 | 1.00 | 1.00 |
| **all** | 30 | 0.97 | 0.97 | 1.00 |

Ready only if the validator passed: 1.00. Gate 0.95: PASS. Misses: [{'kind': 'metric_mismatch', 'seed': 5, 'diagnosed': 'unclear'}].
