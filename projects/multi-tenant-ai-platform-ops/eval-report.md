# Eval report

Cases: 48 (6 incident classes x 8 seeds)

| class | correct | accuracy |
|---|---|---|
| bad-deploy | 6/8 | 0.750 |
| saturation | 8/8 | 1.000 |
| dependency-failure | 8/8 | 1.000 |
| noisy-alert | 8/8 | 1.000 |
| config-drift | 8/8 | 1.000 |
| false-alarm | 6/8 | 0.750 |

- overall accuracy: 0.917 (gate 0.8)
- abstained (inconclusive, handed to a human): 4; confidently wrong: 0 (gate: 0)
- hard variants (decisive evidence partly dropped): 0.867
- every cited evidence id resolves: 1.000
- false alarm yields no action, others yield one: 0.958

Synthetic incidents from the same generator the agent is tested on; seeds 3-5 drop half the decisive log lines and seeds 6-7 drop all of them. This shows the logic is consistent, not that it would hold on real production telemetry.
- miss: bad-deploy seed 6 got inconclusive
- miss: bad-deploy seed 7 got inconclusive
- miss: false-alarm seed 6 got inconclusive
- miss: false-alarm seed 7 got inconclusive
