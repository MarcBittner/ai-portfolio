# Claims

- "Five findings appear, the cluster upgrade first." | src/platform_ops/advise.py:193 | live demo button 1
- "It is refused: 18 workspaces rebuilt, limit 12." | src/platform_ops/advise.py:45 | live demo button 2, then Approve
- "A rebuild of 9 workspaces with no live session passes." | src/platform_ops/advise.py:184 | live demo button 3
- "Drifted workspaces go from 18 to 9." | src/platform_ops/sim.py:94 | live demo apply
- "The cause is an image pull rate limit, with lines 3, 5 and 6 of the log quoted." | src/platform_ops/diagnose.py:60 | live demo button 4
- "Rules pick the cause; the model writes only the explanation." | src/platform_ops/explain.py:70 | read the route and page script
- "Model figures are checked only roughly." | src/platform_ops/explain.py:40 | a second reader showed a wrong version and words passing
- "A change that fails a check cannot be approved, and apply needs approval." | src/platform_ops/api.py:108 | live demo refusal; read apply route
- "Some plan replacements are flagged as data loss." | src/platform_ops/diagnose.py:25 | sample go-07; other plan shapes missed
- "Detectors: five kinds: cluster support under 60 days, old keys or unsigned files, a template failing 10% or more of starts with image pull limits as the largest cause, workspaces on a version other than git's, and idle compute where a 4 hour autostop would save $100 a month or more." | src/platform_ops/advise.py:11 | GET analyze on the live demo
- "Diagnosis: five log patterns." | src/platform_ops/diagnose.py:9 | counted
- "The one matching most lines wins, ties go to the earlier rule, and lines starting with # are skipped." | src/platform_ops/diagnose.py:47 | a second reader tried a tie and comment lines
- "Eval: the seeded platform, 60 generated ones and 100 labelled log snippets." | src/platform_ops/evaluate.py:1 | live demo button 5 showed 61 platforms and 100 snippets
- "What leaves the app: with a service set and the box ticked, the change facts, or the cause, suggested fix, up to four quoted log lines and plan details." | src/platform_ops/explain.py:78 | read the prompt builders
- "State: approvals and audit entries are in memory for the latest 300 sessions." | src/platform_ops/api.py:17 | read the code

## Not run

- A local model service was not set up; model behaviour was seen on the live demo only.
- The terminal demo command was not run.

## Pictures

pending

## Unsure

none
