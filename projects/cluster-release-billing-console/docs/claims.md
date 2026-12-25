# Claims

- "A release is an application version and its configuration together." | internal/cp/release.go:36 | read the Freight struct and the promote request, which carries one freight id
- "Prod needs a passing pre-prod result." | internal/cp/release.go:86 | POST /api/promote fr-101 to prod with a made-up "checks" field: refused, never been through pre-prod
- "A retried event is counted once." | internal/cp/meter.go:79 | same event posted twice: duplicate; same id with qty 9: rejected
- "A provider outage keeps events queued." | internal/cp/meter.go:102 | Provider down, storm, deliver: 50 events stay queued; brought back and delivered: match
- "Money is held as whole millionths of a dollar." | internal/cp/meter.go:197 | read Rates and the line sum; all integers
- "The server holds 300 sessions; a new one beyond that clears them." | internal/server/server.go:29 | read
- "The server reads at most 4096 bytes of a request body." | internal/server/server.go:74 | read
- "A tenant holds at most 4 clusters." | internal/cp/cluster.go:135 | third new acme-research cluster over the API: quota refusal
- "Press Send retry storm: 250 events are sent, 50 recorded and 200 ignored as duplicates." | internal/server/server.go:106 | pressed it on a first visit: Sent 250 events: 50 recorded, 200 duplicates ignored

## Not run

- The live address: this session's network refuses the host. The Try it steps were run with a browser against the program built here.
- `docker build` and `docker run`: no container engine was used.

## Pictures

Pending, added by a script.

## Unsure

Nothing.
