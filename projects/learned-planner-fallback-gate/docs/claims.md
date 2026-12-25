# Claims

- "Collisions are decided by geometry." | src/fallbackgate/sim.py:41 | read plan_clearance and refine; pytest covers a blocked straight line
- "Confidence is fitted on held-out scenes." | src/fallbackgate/pipeline.py:92 | live: temperature 11.206 fitted on 500 held-out; error 0.261 to 0.12
- "The gate is judged by what gets through." | src/fallbackgate/pipeline.py:129 | live policy table shows silent failures and checks per scene
- "A new layout is kept aside." | src/fallbackgate/pipeline.py:76 | live: set Data to new cell layout; learned only 37.7%
- "The learned planner alone succeeds 76.8% of the time, and the gated policy 97.8% with 22 silent failures." | src/fallbackgate/pipeline.py:129 | live and local evaluate at 0.80
- "The robot uses the learned plan more often, and silent failures rise to 138." | src/fallbackgate/pipeline.py:129 | live slider at 0.50
- "The learned plan alone works 37.7% of the time, and the gate now falls back on almost every scene." | src/fallbackgate/pipeline.py:129 | live new layout: learned used 4.4%
- "It helps and does not finish the job: the calibration error on familiar layouts falls from 0.261 to 0.12." | src/fallbackgate/pipeline.py:112 | live offline table and local offline_metrics
- "Why classical scores 100%: scenes the classical search cannot solve are dropped before anything is trained or scored." | src/fallbackgate/sim.py:83 | read make_solvable

- "Move **Use learned plan when confidence** down to 0.50." | src/fallbackgate/pipeline.py:129 | live slider set to 0.50

- "The results table counts 466 checks on a fallback, because the learned attempt is counted too." | src/fallbackgate/pipeline.py:142 | live policy table: classical planner only 466

## Not run

None. All Try it steps were done on the live address.

## Pictures

pending
