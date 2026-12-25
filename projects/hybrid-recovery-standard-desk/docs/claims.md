# Claims

- "One table of limits drives the drill and the gap list." | internal/estate/estate.go:52 | read Standard; Findings and Drill both call target(); plancheck does not import estate
- "A shared part is held to the strictest tier behind it." | internal/estate/estate.go:79 | read users(): min tier; go test ./... passes
- "Gaps are ranked by what depends on them." | internal/estate/estate.go:96 | Priority = score * severity, weights at line 72, sort at 121; POST /api/evaluate on the live address
- "Planning a fix never changes the sample." | internal/web/web.go:36 | evaluate() builds Sample() per request; TestWithLeavesTheOriginalAlone passes
- "The score adds a weight for each dependent service (5, 3 or 1 by tier), times a weight for the kind of gap." | internal/estate/estate.go:72 | read
- "Open the page. Under Failure drill, Azure East US 2 region is selected and the summary reads 0 of 4 services meet their recovery target. 23 gaps open, about 99 engineer days." | internal/web/static/app.js:44 | walked on the live address: that text
- "Press Plan every fix. All 4 services now meet their target and no gaps are open." | internal/web/static/app.js:82 | live: "4 of 4 ... 0 gaps open"
- "The open gap count drops from 23 to 22 and the row is struck through." | internal/web/static/app.js:70 | live: tick first box, "22 gaps open", row class closed
- "The sample plan is shown as blocked, with 3 violations and what to change for each." | examples/plan.json:1 | live and go run ... check: 3 violations
- "Resources of these five types also need tier and owner tags." | internal/plancheck/plancheck.go:61 | a plan with only a linux VM gave "Passes: 0 resources checked."
- "A part that is hit and has a copy elsewhere fails over and loses at most 5 minutes of data." | internal/estate/estate.go:194 | read min(c.BackupMinutes, 5)
- "the web check takes plans up to 1 MB." | internal/web/web.go:64 | read MaxBytesReader 1<<20; not sent an over-size plan

## Not run

- Nothing under Try it was left out; all steps were walked on the live address.

## Pictures

- pending

## Unsure

- none
