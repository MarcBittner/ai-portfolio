# Claims

Format: "sentence" | file:line | what was run. The app was run locally with `go run ./cmd/vidlab` and no model gateway; `go test ./...` and `go run ./cmd/vidlab eval` passed.

- "Under Comparison on identical faults, per-stage checkpoints waste 3.6% of spend against 17.3% for retrying the whole video, at $0.373 against $0.429 per processed minute, as the simulation counts them." | internal/pipeline/pipeline.go:105 | pressed the button: the table showed these values
- "Weak evidence means no model call." | internal/answer/answer.go:23 | pressed the last sample and Ask: "abstained before any model call"; go test with a spy model
- "The app skips the model when fewer than 34% of the question's counted words match any one segment and no segment reaches a similarity of 0.30." | internal/answer/answer.go:24 | same
- "Both tests must fail, so an off-topic question that shares a few words can still get an answer." | internal/answer/answer.go:24 | POST "how do I check my forklift tires before surgery" to clinic: answered with a blood thinner segment
- "A reply must cite a retrieved segment." | internal/answer/answer.go:97 | go test: unretrieved, missing and unsupported citations fell back
- "It needs an id such as [v01.1.1] from the three retrieved, and at least half of its content words must be in that segment." | internal/answer/answer.go:88 | same
- "The test counts words, so a reply that reuses them but reverses the meaning passes." | internal/answer/answer.go:97 | temporary test on a copy: "Chewing gum before surgery is acceptable. [v06.1.2]" was accepted
- "When the evidence is strong enough but there is no gateway, the call fails or the reply is rejected, it shows the top segment's own text, labelled "extractive fallback"." | internal/answer/answer.go:59 | ran with no gateway: label shown; go test for busy and failed calls
- "That is a quote, which may not answer the question." | internal/answer/answer.go:59 | read the branch
- "Each customer has its own index." | internal/search/search.go:105 | go test tenant isolation across the search modes
- "Retrieval eval at the bottom." | internal/search/eval.go:20 | loaded the page

## Not run
- The Try it steps on the live address: this session's network does not allow it. All four were run on a local copy with a browser.
- A real model gateway: none is reachable from here, so model replies were only tried with the test fake.
- git clone command: the repository was already checked out.

## Pictures
pending (docs/main.webp, docs/after.webp)

## Unsure
none
