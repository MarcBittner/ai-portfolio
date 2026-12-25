# Claims

- "The verdict comes from code." | src/IdentityPosture.Api/Core.cs:63 | read Check; live verdicts tagged decided by code
- "The 14 rules are data in `spec.json`, and the model has no way to change the result." | src/IdentityPosture.Api/Program.cs:28 | read the check route: the verdict is set before the model is called
- "A missing figure is not guessed." | src/IdentityPosture.Api/Core.cs:68 | local app: empty facts gave needs-info
- "It gives needs-info, even when another rule fails." | src/IdentityPosture.Api/Core.cs:68 | dotnet test Missing_measurement_abstains_even_when_another_rule_fails passed, 17 tests
- "The model is asked only about problems." | src/IdentityPosture.Api/Explain.cs:44 | dotnet test Model_is_not_called_for_a_pass passed
- "Citations are checked." | src/IdentityPosture.Api/Core.cs:98 | dotnet test Verify_rejects_invented_or_missing_citations passed; live model text marked verified
- "The labelled cases guard the rules." | src/IdentityPosture.Api/Evaluate.cs:16 | live eval: overall 1, baseline 1
- "Status and evidence for each of 14 rules" | src/IdentityPosture.Api/Core.cs:63 | GET /health answered rules 14
- "Runs the 21 labelled cases and reports per class" | src/IdentityPosture.Api/Evaluate.cs:16 | GET /health answered cases 21

- "Cases: 21 labelled cases: 10 block, 6 review, 2 pass and 3 needs-info." | src/IdentityPosture.Api/baseline.json:1 | live eval table showed these counts

## Not run

- `docker build`: images are not built on this machine.

## Pictures

pending

## Unsure

none
