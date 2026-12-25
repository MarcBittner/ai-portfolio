# Claims

- "The verdict comes from code, not from a model." | src/cfnimport/plan.py:110 | POST /api/plan and the browser steps with no gateway set gave the same states; `note` is the only call to llm (src/cfnimport/narrate.py:55)
- "The import is refused while the predicted plan shows a difference." | src/cfnimport/api.py:78 | tests/test_import.py; live page: Core stack Blocked until the code was changed. Break attempt: a database template that omits the instance class against a running db.r6g.16xlarge gave state ready, so the limit is stated
- "It also needs a name, which is not verified." | src/cfnimport/api.py:80 | POST /api/import without approver answered "Refused: an approver name is required."
- "The model's text gets a limited check." | src/cfnimport/narrate.py:35 | problem_with: "safe to apply", "0 to destroy" and aws_s3_bucket.made_up rejected; "Apply this, it is harmless." and "Destroys 0 resources." passed
- "The page shows when code wrote the text." | src/cfnimport/narrate.py:59 | live page showed "written by ... checked against the plan"; with urlopen replaced by a reply of the wrong shape, POST /api/note answered 500
- "Retiring the old stack is checked apart from the import." | src/cfnimport/retire.py:6 | POST /api/retire with retain true and no receipt was refused; a template with DeletionPolicy Retain was allowed after import with no tick
- "It answers "Refused" before an import." | src/cfnimport/retire.py:12 | POST /api/retire with no receipt answered "Refused: Terraform does not own these resources yet. Import first."
- "Ten labelled cases, next to a shortcut that calls each stack ready" | src/cfnimport/evaluate.py:26 | live page: "Run the labelled cases" gave 10 of 10 for the app, 3 of 10 for the shortcut

## Not run

- `terraform plan` on a real account: there is no cloud account here.
- The Run it block was run in a copy of the folder with Python 3.13 (17 tests passed, the server answered /health), not with 3.11.

## Pictures

Pending.

## Unsure

Nothing.
