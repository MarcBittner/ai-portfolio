# Claims checked: gpu-deploy-admission

- "Platform settings are applied to a copy, then the rule is checked again." | policy.go:293 | Try it step 4 in the app; go test ./...
- "A problem that the change did not remove is still refused." | policy.go:298 | read Evaluate
- "An image in a container list needs a signature that matches its repository and digest." | registry.go:65 | attack "Borrow another repository's signed digest": refused
- "The policy refuses a container marked privileged: true rather than editing it." | policy.go:236 | attacks "Hide a privileged init container" and "Attach a privileged debug container": refused
- "The team label is trusted." | policy.go:266 | posted the compliant sample relabelled speech in tenant-speech: allowed; with a nodeSelector: allowed
- "Check a deploy | Judges a pasted manifest against eight rules and offers a fixed copy" | policy.go:18 | counted the rules
- "Fix the road, not the teams | Counts how many of 24 sample deploys miss each rule, and lets the platform apply three settings" | scenarios.go:146 | step 4 in the app
- "With Vision team: GPU notebook built on a laptop selected, press Check deploy. It is rejected with 7 things to fix." | policy.go:278 | step 1 in the app
- "The count rises to 22 of 24." | scenarios.go:146 | step 4 in the app
- "in a list of variables, names starting with NVIDIA_ are refused, as is a non-empty envFrom list." | policy.go:256 | attacks in the app
- "Limits: a JSON value over 64 KiB is refused." | main.go:23 | posted 70000 bytes: 400

## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy.
- The Docker image was not built. No real cluster called the webhook.

## Pictures
pending

## Unsure
