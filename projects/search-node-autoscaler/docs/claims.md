# Claims

Line numbers are in this project. "Live" means steps done in a browser on the live address; "local" means the server built from this folder.

- "Code decides, the model only words it." | internal/scale/scale.go:149 | go test ./... ok; local run with no endpoint gave the same decisions
- "A new number means the text is dropped." | internal/llm/llm.go:41 | go test ./internal/llm TestValidate and TestAskFallsBack: a reply with 9.99 was replaced
- "The review must repeat the verdict." | main.go:78 | live: Review this run showed the template, rejected for not repeating the minutes over target
- "It works without a model." | internal/llm/llm.go:61 | local: go test ./. TestAPI with no gateway returned source template
- "It does not drain below a floor set by the policy minimum, the number of shard copies and the disk limit." | internal/scale/scale.go:205 | go test TestNeverBreaksFloorOrCap ok; live night lull ended at 3 nodes
- "Seven hand-worked cases, run on demand" | internal/scale/eval.go:22 | go run . eval and live Run the cases: 7 of 7 pass
- "Four load traces, and a policy you can edit" | internal/scale/scenarios.go:55 | live: four buttons

## Not run

- Nothing. Max nodes was set to 5 on the live page and Run the controller showed the new resource.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
