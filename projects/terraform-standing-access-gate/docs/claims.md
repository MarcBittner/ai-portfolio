# Claims

Line numbers are in this project. "Live" means steps done in a browser on the live address.

- "The model has no say in a verdict." | internal/policy/policy.go:57 | go test ./... and ./run.sh lint with no model: block, 3 findings
- "The grant comes from a fixed list." | internal/grant/grant.go:125 | go test ./internal/grant; ./run.sh eval Grant limits 9/9
- "Some asks are refused." | internal/grant/grant.go:54 | live Try an over-broad ask: refused; eval cases with admin, forever and access key refused
- "The requester cannot approve." | internal/grant/grant.go:273 | live: approve as the requester turned down, approve as lead made it active
- "It works without the model." | internal/grant/grant.go:236 | go test ./internal/grant and ./run.sh eval use the keyword parser
- "Both the trust policy and the permission policy carry a `DateLessThan` condition on the expiry time." | internal/grant/grant.go:167 | live: both shown with the same timestamp
- "Actions and resources belong to four tasks and three services, and the request text must contain the service name and a task word." | internal/grant/grant.go:36 | read the task table and Decide

## Not run

- The model-off path of Try it on the live address; a live model read the request. It was run through tests and eval.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- What AWS does with the date condition: not tried, and the README says so.
