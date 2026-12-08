# Eval (offline, deterministic)

## dev: 52 lines, accuracy 1.0000, flagged 12, wrong 0 (flagged 0, confident 0)

| class | n | correct | accuracy |
|---|---|---|---|
| battery | 2 | 2 | 1.0000 |
| board | 2 | 2 | 1.0000 |
| cable | 2 | 2 | 1.0000 |
| connector | 5 | 5 | 1.0000 |
| display | 3 | 3 | 1.0000 |
| enclosure | 9 | 9 | 1.0000 |
| mechanical | 6 | 6 | 1.0000 |
| packaging | 2 | 2 | 1.0000 |
| passive | 13 | 13 | 1.0000 |
| semiconductor | 8 | 8 | 1.0000 |

## heldout: 16 lines, accuracy 0.5625, flagged 9, wrong 7 (flagged 7, confident 0)

| class | n | correct | accuracy |
|---|---|---|---|
| battery | 1 | 1 | 1.0000 |
| board | 1 | 1 | 1.0000 |
| connector | 1 | 1 | 1.0000 |
| enclosure | 2 | 1 | 0.5000 |
| packaging | 1 | 1 | 1.0000 |
| passive | 6 | 1 | 0.1667 |
| semiconductor | 4 | 3 | 0.7500 |

## number-drift probes: 6/6

gate: {"dev_accuracy": true, "heldout_confident_wrong": true, "drift_detected": true} -> PASS

