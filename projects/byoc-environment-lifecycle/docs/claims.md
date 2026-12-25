# Claims checked for README.md

- "The plan comes from code, not from a model." | internal/env/plan.go:70 | env and fleet do not import the llm package; `envctl plan` printed a plan with no gateway set.
- "Give us a public API endpoint" | internal/env/spec.go:70 | piped that sentence into `envctl plan`: no BLOCKED line for it.
- "Provisioning needs a ready plan, a name and that plan's hash." | internal/fleet/fleet.go:74 | curl with a blank name, hash "beef" and a residency-blocked plan: each rejected. Name "zzz" was accepted.
- "The rollback does not pretend to downgrade the cluster." | internal/fleet/fleet.go:122 | live page: after the injected failure it showed control plane 1.31 and node pool 1.30.
- "The plan lists nine modules and this customer's variables." | internal/env/plan.go:105 | live page, bank sample: nine rows.
- "Eval: twelve labelled notes written alongside the rules, so it catches regressions only." | internal/eval/eval.go:37 | `envctl eval` printed cases=12 PASS=true.

## Not run
- The browser prompt on Decommission was answered by script, not typed by hand.
- The Dockerfile was not built.

## Pictures
- pending: docs/main.webp and docs/after.webp

## Unsure
- none
