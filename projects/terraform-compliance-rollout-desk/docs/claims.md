# Claims

- "Reset to all hand edits" | src/tfdesk/static/index.html:1 | the button name; live demo press restored five ticks
- "The starting estate is read from the Terraform files in `infra/`." | src/tfdesk/estate.py:105 | live demo: 18 resources parsed
- "A release request is blocked while its hand edits leave drift or a high finding." | src/tfdesk/api.py:65 | live demo step 5 blocked; API call with active [] was promoted
- "When the release gate says rollback, traffic returns without a person." | src/tfdesk/rollout.py:62 | rollout.run for each strategy and scenario: errors, latency, schema rolled back, slow-leak promoted with warning
- "Compliance findings carry the controls they relate to." | src/tfdesk/compliance.py:12 | live demo list
- "The page opens with five hand edits ticked." | src/tfdesk/estate.py:123 | live demo
- "The gate is blocked by 5 drift findings and 4 high compliance findings." | src/tfdesk/pipeline.py:21 | live demo

## Not run

None of the Try it steps.

## Pictures

Pending.

## Unsure

Nothing.
