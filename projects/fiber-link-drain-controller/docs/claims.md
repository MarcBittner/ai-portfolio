# Claims

Line numbers are in this project. "Live" means steps done in a browser on the live address.

- "The model writes prose only." | internal/server/server.go:87 | read the handlers: the note handler is the one that calls the model; live Write the note returned text only
- "A draft needs real events and known figures." | internal/llm/llm.go:52 | go test ./internal/llm: invented number, invented citation and uncited reply rejected. A live draft that said a person had been notified passed, which is why meaning is listed as unchecked
- "A drain has to pass a check." | internal/ctl/ctl.go:213 | live cases 4 and 5 refused; go test TestOnlyPathIsHeldAndPaged and TestOverloadingDetourIsRefused ok
- "One bad probe on a healthy link moves no traffic." | internal/ctl/ctl.go:124 | live case 2: watch then dismiss
- "An edit that leaves the old hash shows up." | internal/ctl/ctl.go:188 | live Try to edit a record: detected; go test TestChainDetectsEditAndRemoval ok

## Not run

- Nothing from Try it.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
