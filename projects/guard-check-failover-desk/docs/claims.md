# Claims checked: guard-check-failover-desk

- "A slow replica does not have to hold up the check." | internal/guard/pool.go:299 | steps 1 and 2 in the app; go test -race ./...
- "With protection, if the first replica has not answered after 90 ms, a second one is asked, if another replica is available." | internal/guard/pool.go:19 | read Screen
- "All attempts share one 400 ms limit, so trouble on several replicas can still leave a check unanswered." | internal/guard/pool.go:251 | read Screen
- "Repeated failure ejects a replica for a while." | internal/guard/pool.go:222 | read report and pick
- "Three failures in a row mark it ejected, and protected checks skip it." | internal/guard/pool.go:21 | read constants
- "With no answer, the call is blocked unless a load run says otherwise." | internal/guard/pool.go:310 | go test -race ./... (TestNoReplicaFailsClosedOrOpen)
- "The single call screen blocks." | internal/guard/api.go:60 | read the route: FailOpen not set
- "A new detector is tested before it joins." | internal/guard/ops.go:217 | steps 3 and 4 in the app
- "It must not miss an attack the current one blocks, or block a good call the current one allows." | internal/guard/detect.go:87 | read Gate
- "The test is 16 fixed calls, so other regressions pass." | internal/guard/detect.go:56 | counted Samples
- "Release a new detector | Replaces replicas after testing each new one on 16 labelled calls" | internal/guard/detect.go:56 | counted Samples
- "After v2 is promoted, going back to v1 fails the test." | internal/guard/detect.go:87 | posted rollout v1 while serving v2: stopped
- "Rewording a command, such as writing rm -fr, gets through." | internal/guard/detect.go:21 | posted "shell: rm -fr /var": allow
- "In that mode fault runs and rollouts are refused." | internal/guard/ops.go:57 | read; go test -race ./...

## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy.
- The Docker image was not built. The manifest was not applied to a cluster.

## Pictures
pending

## Unsure
