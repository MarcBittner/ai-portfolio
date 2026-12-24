# Claims

Format: "sentence" | file:line | what was run. The app was run locally with `go run .`; `go test ./...` passed.

- "The check reads the planned resource changes." | rules.go:48 | POST a plan to /api/releases/REL-202/check; findings followed the plan's resource_changes, an unknown resource type gave no finding
- "It judges the resources listed in the plan, not the release title." | rules.go:68 | same call with inline ingress, a port range from 443 and an IPv6 range: all three passed, so the limit is stated
- "A held release is refused by the server." | model.go:165 | checked REL-202, then POST roll: 409
- "The rollout call accepts only a release whose last check did not hold it, so the greyed button is not alone." | model.go:165 | POST roll on held REL-202 gave 409; after checking a harmless plan the same release rolled out
- "Burn rate is how fast the error budget is spent." | model.go:181 | REL-203 in the page: 0.8x at 5%, 23.6x at 25%, rolled back
- "Each step is measured against that service's own target, and at 14.4 times or more the release stops." | model.go:182 | REL-203 stopped at 25%; REL-202 ran all four steps
- "In this demo the error rates are preset for each release, so editing the plan does not change them." | seed.go:68 | replaced REL-203's plan with a harmless one, checked and rolled: still rolled back
- "A review stays open until it is filled in." | model.go:223 | pressed Close review empty and POSTed a blank cause: refused
- "The server needs a cause, a follow-up action and an owner that are not blank." | model.go:223 | same
- "Under a quarter left is a caution." | rules.go:189 | REL-202 check showed 18% left as a caution
- "Lists the four sample releases and their status" | seed.go:54 | loaded the page

- "Checking a different plan can clear a hold that came from the plan; a missing runbook or a spent budget still holds it." | rules.go:187 | swapped REL-202 to a harmless plan and rolled it out; REL-204 stayed held for the runbook

## Not run
- The Try it steps on the live address: this session's network does not allow it. All five were run on a local copy with a browser.
- git clone command: the repository was already checked out.

## Pictures
pending (docs/main.webp, docs/after.webp)

## Unsure
none
