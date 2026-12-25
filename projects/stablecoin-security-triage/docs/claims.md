# Claims: stablecoin-security-triage

- "Code decides the findings; the model only words them." | internal/agent/agent.go:75 | go run eval (./run.sh eval): verdicts with no model. Live: 12 findings before any Explain.
- "The tools are read-only, and the guard is code." | internal/guard/guard.go:46 | ./run.sh test. Live: both probe buttons read BLOCKED.
- "A second check drops look-alikes." | internal/eval/eval.go:91 | eval: verifier off reports 19, on reports 12.
- "Each detection rule is tested on the day's events." | internal/detect/detect.go:87 | eval: rules 9/9 with the verifier.
- "Evidence can be run again." | internal/server/server.go:261 | Live: Replay read identical; eval replay 34/34.
- "Severity: each reason adds points; 6 or more is critical, 4 or more high, else medium." | internal/agent/agent.go:75 | Read.
- "The gate asks for precision of at least 0.95, recall of at least 0.90, no look-alike reported, evidence that repeats and rules that pass." | internal/eval/eval.go:77 | ./run.sh eval: PASS.
- "Each visitor id gets 12 Explain requests an hour." | internal/server/server.go:39 | Read; not run.
- "The server keeps the newest 40 scans in memory and refuses a new one while 6 of them are still running." | internal/server/server.go:100 | Read; not run.

## Not run
- The per-visitor limit and the scan caps were read, not run.

## Pictures
Pending.

## Unsure
Nothing.
