# Claims

Format: `- "<sentence>" | file:line | what was run`. The app was run locally with no gateway.

- "Code decides and the model writes a note." | internal/fleet/fleet.go:179 | ran the three alerts with no gateway
- "The causes are four fixed text matches, so a problem worded differently is missed." | internal/fleet/fleet.go:163 | code read
- "A note must cite real evidence." | cmd/fleetboard/narrate.go:29 | go test
- "It needs an id such as E1, and a plain id that is not on the alert drops the note." | cmd/fleetboard/narrate.go:34 | go test
- "Some commands drop the note." | cmd/fleetboard/narrate.go:26 | code read
- "Approval runs nothing." | cmd/fleetboard/web/index.html:58 | pressed the buttons in the browser
- "When no page applies, a ticket is raised at about 75% of that, or at about the allowed error rate over six hours." | internal/fleet/fleet.go:72 | code read

## Not run

- The live demo: the address was refused by the network here.
- The git clone command.
- A real model gateway.

## Pictures

pending (docs/main.webp, docs/after.webp)

## Unsure

None.
