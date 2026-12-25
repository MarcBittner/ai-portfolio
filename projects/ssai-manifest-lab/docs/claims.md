# Claims

- "The linter and the triage rules produce the findings and the cause before a model is asked." | internal/server/server.go:196 | local run: findings and cause shown with no gateway
- "Code decides, the model words." | internal/server/server.go:196 | read the code
- "A new reply is checked before it is shown." | internal/llm/llm.go:46 | ./run.sh eval: 4 of 4 bad replies rejected
- "No model is needed." | internal/llm/llm.go:74 | local run with no gateway showed the fixed text
- "Triage may decline." | internal/triage/triage.go:60 | INC-4 returned unclear
- "A live list holds up to eight segments." | internal/hls/model.go:12 | read the code
- "Each 120 second cycle has 90 seconds of content and a 30 second ad break." | internal/hls/model.go:13 | read the code
- "The peak load button refuses a second run while one is going, and a run is capped at 5,000 viewers." | internal/load/load.go:13 | read the code

## Not run
- `git clone`: the commands after it were run from a sparse checkout.
- A model gateway was not used.

## Pictures
pending

## Unsure
none
