# Claims
- "**The model proposes, code decides.**" | src/planner.ts:102 | npm test covers screening and filling; browser ran with keyword rules
- "**Approval is for one exact basket.**" | src/takes.ts:74 | npm test "no orders without approval of the exact basket"
- "**Unknown is not failed.**" | src/executor.ts:42 | browser: crash then Resume found the order and did not resend
- "**The weekday check has a small mandate.**" | src/takes.ts:171 | browser: second check asked for approval
- "**Outside agents have no order tool.**" | src/mcp.ts:5 | npm test "MCP exposes no way to trade"
- "replays 500 random fault sequences" | src/eval.ts:28 | npm run eval: 0/500 duplicates, plain loop 400/500

## Not run
- The model paths with a live model: no gateway was set.
## Pictures
- pending
## Unsure
- none
