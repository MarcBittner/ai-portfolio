# Claims

Format: `- "<sentence>" | file:line | what was run`. The app was run locally with no gateway.

- "Code decides and the model only words the note." | internal/server/server.go:129 | ran with no gateway and with a fake one
- "The note's digits are checked against the facts." | internal/llm/llm.go:52 | code read
- "A reply with a plain number such as 777 that the facts lack is replaced by the template." | internal/llm/llm.go:52 | fake gateway replies, plus code read
- "Event tags are checked." | internal/llm/llm.go:42 | fake gateway reply citing E999
- "Install needs a passing account." | internal/stack/controller.go:37 | go test
- "The controller repairs the two hand edits and the lost node." | internal/stack/controller.go:78 | go run . eval and the browser
- "An unknown field inside the document is refused." | internal/stack/account.go:42 | code read
- "The report turns degraded, then healthy again." | internal/stack/controller.go:154 | pressed the buttons
- "One model drops to 1 of 2 replicas." | internal/stack/controller.go:126 | pressed Lose a GPU node
- "The health report shows 11 of 11 resources ready." | internal/stack/account.go:206 | pressed Approve and install
- "The line under the note starts with "Written by", and the eval shows 24 of 24 cases pass." | internal/stack/eval.go:22 | go run . eval
- "The page opens on a fresh account and says 7 of 7 checks fail." | internal/stack/samples.go:10 | opened the page

## Not run

- The live demo: the address was refused by the network here.
- The git clone command.
- A real model gateway.

## Pictures

pending (docs/main.webp, docs/after.webp)

## Unsure

None.
