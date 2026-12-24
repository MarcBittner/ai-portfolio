# Claims

Format: "sentence" | file:line | what was run. The app was run locally with `go run .`; `go test ./...` passed.

- "Read the headline: the studio owns 11 of 11 services by Q2 2028, matchmaking in Q4 2027, and live cost passes the budget." | internal/plan/plan.go:291 | loaded the page: headline said this
- "Under Team and live cost, the last quarter drops from $352k to $317k, inside the $330k budget." | internal/plan/plan.go:265 | ticked both boxes: last quarter went $352k to $317k
- "Work on a service players cannot play without starts only when its discipline has at least the chosen number of engineers." | internal/plan/plan.go:225 | go test (rotation test); agreed plan in the page starts no infra player-facing work in Q1
- "The count is the discipline's team that quarter, not its spare time." | internal/plan/plan.go:218 | read the branch; engineers() is used, not free
- "A service already taken over stays taken over if the team shrinks later." | internal/plan/plan.go:210 | read the branch: owned services are skipped
- "Each open check adds a quarter of one engineer's quarter to the work, so missing runbooks and drills can push dates." | internal/plan/plan.go:189 | ticked Matchmaking's four checks: Q4 2027 became Q3 2027
- "All checks cost the same." | internal/plan/plan.go:13 | read: one gateEffort constant
- "A service is not started until the services it needs are owned." | internal/plan/plan.go:223 | go test (needs owned first); chose In-game chat first
- "It can start in the same quarter they are finished." | internal/plan/plan.go:242 | agreed plan in the page: lobby works in Q1, the quarter login is owned
- "The planner builds both and lists takeover quarters that differ." | internal/plan/plan.go:266 | ticked the region launch: moved list appeared
- "A change in cost or spare time alone is not listed." | internal/plan/plan.go:280 | ticked off-peak after the launch: list unchanged while cost fell

## Not run
- The Try it steps on the live address: this session's network does not allow it. All five were run on a local copy with a browser.
- git clone command: the repository was already checked out.

## Pictures
pending (docs/main.webp, docs/after.webp)

## Unsure
none
