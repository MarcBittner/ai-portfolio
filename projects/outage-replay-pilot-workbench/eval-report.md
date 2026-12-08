# Eval report

Synthetic incidents only: this grades the analysis against generated outages with stored ground truth, not against real traffic.

| incident class | seeds | correct | median min to correct | evidence recall | precision | false causes |
|---|---|---|---|---|---|---|
| connection-pool-shrunk | 8 | 1.0 | 0.0 | 1.0 | 1.0 | 0 |
| cache-ttl-flag | 8 | 1.0 | 2.0 | 1.0 | 1.0 | 0 |
| security-group-narrowed | 8 | 1.0 | 2.0 | 1.0 | 1.0 | 0 |
| latency-blip | 8 | 1.0 | 0.0 | None | None | 0 |
| ALL | 32 | 1.0 | 1.0 | 1.0 | 1.0 | 0 |

Correct rate when one signal is not connected:

| signal removed | connection-pool-shrunk | cache-ttl-flag | security-group-narrowed | latency-blip |
|---|---|---|---|---|
| logs | 0.0 | 0.0 | 0.0 | 1.0 |
| traces | 1.0 | 1.0 | 1.0 | 1.0 |
| deploy | 0.0 | 1.0 | 1.0 | 1.0 |
| iac | 1.0 | 1.0 | 0.0 | 1.0 |
| flag | 1.0 | 0.0 | 1.0 | 1.0 |
| config | 1.0 | 1.0 | 1.0 | 1.0 |

Gate (correct >= 0.95, recall >= 0.8, precision >= 0.8, no false causes): PASS
