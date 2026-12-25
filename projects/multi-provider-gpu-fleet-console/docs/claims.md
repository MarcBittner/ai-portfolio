# Claims

Line numbers are in this project. "Live" means steps done in a browser on the live address.

- "The model reads, code decides." | internal/fleet/jobs.go:58 | live Find me GPUs: a model read the sentence, the plan table came from code
- "A reading must be backed by your words." | internal/assist/assist.go:108 | go test ./internal/assist ok
- "A customer update is checked first." | internal/assist/assist.go:175 | go test ./internal/assist ok; live draft passed and said the fault caused the cordon, which is why cause and effect are listed as unchecked
- "Another company's cluster looks absent." | internal/fleet/world.go:170 | live: Try to open another company's cluster answered not found
- "A sale can be undone." | internal/kube/kube.go:233 | go test ./internal/fleet ok; live Take them back returned the nodes
- "The lab sees 18 nodes of 8 GPUs in four clusters, with use over four days" | internal/fleet/world.go:134 | live: tiles showed 4 clusters and 144 GPUs
- "It is refused selling, running and cordoning, but can still reset the demo." | internal/authz/authz.go:32 | live: Dana's Sell idle GPUs refused with role message

## Not run

- `npm install` of the Dockerfile's image build; `npx` with the same tsc version was run, then `go run`.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
