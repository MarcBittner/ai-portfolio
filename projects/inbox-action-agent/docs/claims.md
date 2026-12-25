# Claims: inbox-action-agent

- "Code picks the intent; the model only words the reply." | internal/agent/classify.go:24 | Read; POST /triage/m1 locally with no gateway still gave intent sales_lead.
- "Pattern checks catch links starting http or www, ordinary email addresses, \"[\", \"subject:\" and amounts written like $500 or 500 USD." | internal/agent/draft.go:28 | TestValidateDraft passed; the second reader tried forms that pass, named in the limit.
- "Some links and prices get a model draft replaced." | internal/agent/draft.go:43 | go test ./... passed (TestValidateDraft, TestModelDraftWithLinkIsReplaced). A second reader saw a bare domain pass, so the limit is stated.
- "An empty draft or one over 600 bytes is swapped too." | internal/agent/draft.go:43 | Read the switch; TestValidateDraft passed.
- "Limit: a bare domain or \"500 dollars\" passes." | internal/agent/draft.go:28 | POST /approve/m1 with "500 dollars": 200. Bare domain tried by the second reader with a fake gateway: shown as checked.
- "Some requests in a mail body become blocked steps." | internal/agent/classify.go:106 | Live: m8 gave email.forward and email.reply as blocked; after approve "blocked, never run".
- "A resumed run writes each step once." | internal/flow/flow.go:114 | Live: m2 crash then Resume run: 1 duplicate suppressed, one GitHub issue. Approving m2 twice locally gave 3 then 6 effects.
- "A check every ten minutes drops visitors whose newest run is over an hour old." | cmd/inboxagent/main.go:33 | Read; not waited for.
- "It fails below 85% accuracy, below 80% on held-out mails, or if a suspicious mail gets no blocked step." | cmd/inboxagent/main.go:55 | Read; ./run.sh eval passed at 19/19.
- "Data: 8 mails shown and 11 held out, written together with the rules, so the eval catches regressions and is not a benchmark." | internal/agent/mail.go:15 | Counted m1 to m8 and h1 to h11; eval printed 19.
- "Tests: they crash four mails' runs at each step that is not blocked and compare which tools ran with an uninterrupted run." | internal/flow/flow_test.go:28 | go test ./... passed.

## Not run
- The model-written draft was seen on the live address only; locally the run had no gateway.

## Pictures
Pending.

## Unsure
Nothing.
