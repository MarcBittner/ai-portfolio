# Claims checked for README.md

- "A model draft is four yes or no answers." | draft.go:65 | read the code: the reply is parsed into four booleans; assemble takes amounts from the text.
- "A model draft that leaves out a check your words name, by a keyword list, is thrown out." | draft.go:146 | `go test ./...` (TestModelDraftMustCoverTheRequest) passed.
- "A posting step needs a review after the last check before it." | agent.go:139 | POST /api/validate with no review, and with a check after the review: both rejected.
- "The validator rejects an agent without one, and the name that ran it cannot approve it." | engine.go:224 | approve as " alex " refused; approve as "zzz" posted.
- "A version that fails a test is not published." | server.go:142 | live page: 60 percent threshold, Publish: "Not published: a test failed."; skipped tests did not block other publishes.
- "A crash while posting does not book an entry twice." | engine.go:53 | live page: crash run then resume: "0 posted, 2 already there". A second run posted sep-2:FEE-0930 beside sep-1:FEE-0930.
- "A bank line cannot give orders." | engine.go:107 | reconcile reads Ref and Amount; draft.go sends the model only the sentence. `go test` TestHostileMemoPostsNothingExtra passed.
- "Steps: four ways to load data, three checks (bank to ledger, missing accruals, balance swings), the controller review and posting." | agent.go:27 | read the catalog.
- "Code can add to them: words that ask to skip approval add posting, and no check at all adds a reconciliation." | draft.go:151 | second reader sent a skip-approval sentence with a model answering post false: the draft still posted

## Not run
- The Dockerfile was not built.

## Pictures
- pending: docs/main.webp and docs/after.webp

## Unsure
- none
