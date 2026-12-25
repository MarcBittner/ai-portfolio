# Claims, for the reviewer

- "An accepted event is applied once." | internal/rpipe/pipe.go:146 | same event sent twice: duplicate; live resend: nothing applied
- "The source and the event id form its key: the same content again is a duplicate, and changed content that passes the field checks is kept aside as a conflict." | internal/rpipe/pipe.go:146 | POST duplicate and changed time
- "values holding a bar character can hide a change" | internal/rpipe/pipe.go:88 | a reader sent two different events that compared equal
- "times are compared to the second" | internal/rpipe/pipe.go:95 | a half second difference counted as duplicate
- "Accepted events can arrive in either order." | internal/rpipe/pipe.go:168 | replay identical, live and local
- "A return's status is its furthest stage, and each stage keeps its earliest time." | internal/rpipe/pipe.go:168 | read apply
- "of two events with one key and different content, the first to arrive wins" | internal/rpipe/pipe.go:147 | POST later conflicting event: kept aside
- "Each source may send its own kind of event." | internal/rpipe/pipe.go:44 | kiosk refund rejected
- "nothing checks who sent it" | internal/rpipe/server.go:46 | POST with source refunds and no sign-in: applied
- "The limits are data." | internal/rpipe/analytics.go:19 | read Rules
- "400 returns arrive as 2002 events, and each event is counted as applied, duplicate, conflict or rejected." | internal/rpipe/feed.go:40 | live and eval
- "The table shows the oldest 15" | cmd/retpipe/web/index.html:66 | live walk: 64 stuck, showing 15
- "it is fixed at 2026-12-14 12:00 UTC" | internal/rpipe/feed.go:9 | POST dated 2026-12-20: rejected
- "The last 500 rejected or conflicting events are kept, and the page shows the latest 40." | internal/rpipe/server.go:73 | read
- "Needs Go 1.22 or newer." | go.mod:3 | go test and eval ran

## Not run

- `go run ./cmd/retpipe`: the built binary was run instead.

## Pictures

Pending.

## Unsure

- None.
