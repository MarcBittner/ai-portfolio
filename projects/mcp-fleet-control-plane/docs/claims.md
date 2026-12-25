# Claims

- "Code judges a proposal before you can approve it." | internal/fleet/action.go:136 | go test ./..., eval 8/8 rejected 3/3 accepted
- "It accepts pausing a top priority server if that lowers the count." | internal/fleet/action.go:147 | live POST /api/state with applied pause t-initech/code-exec-mcp on zone-outage-c: no violations
- "A bad model answer gives way to the rule planner." | cmd/fleetplane/main.go:170 | live Ask copilot: model proposed drain n9, refused, rule planner shown
- "The model sees a short summary." | internal/fleet/plan.go:68 | read Summary and askModel
- "The server replays your approvals each time." | internal/fleet/scenario.go:68 | read WithApplied; walked Use rule planner, Approve and apply on the live page
- "In this incident the checker refuses each one and says why." | cmd/fleetplane/main.go:200 | walked all three buttons on the live page
- "Shows 12 nodes in 3 zones, what runs on each and the problems found" | internal/fleet/fleet.go:113 | read Seed; live page

- "Proposes one of five actions: drain, pause, scale, isolate or do nothing" | internal/fleet/action.go:27 | read ParseAction and Apply; unknown kinds refused

- "The browser sends the incident and the approved actions, and they are judged again, at most 12 of them." | cmd/fleetplane/main.go:56 | second reader: 13 approvals gave bad request

## Not run

- All Try it steps were walked on the live address.

## Pictures

- pending

## Unsure

- none
