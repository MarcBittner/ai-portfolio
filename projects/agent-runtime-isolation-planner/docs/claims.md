# Claims

Line numbers are in this project. "Live" means steps done in a browser on the live address.

- "Code picks the isolation level, the model only advises." | plan.go:72 | go test ./... ok; live Prompt-injection refused
- "The minimum level comes from 14 text rules." | analyze.go:37 | counted the rule table
- "The lowest level is gVisor." | analyze.go:66 | go test ./... ok
- "The level the code needs is kept when it meets the budget." | coldstart.go:122 | go test ./... ok; live GPU speech agent missed the budget
- "The model's note is checked for level names." | llm.go:150 | go test ./... ok
- "They come from web addresses written in the source" comments included | analyze.go:87 | local copy test: an address in a comment was listed
- "an agent that matches the GPU rule and a microVM rule, but no refusing rule, gets no plan, and the request fails." | coldstart.go:103 | local copy test: nil pointer panic for a CUDA base with exec(

## Not run

- The Dockerfile image build.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
