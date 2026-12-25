# Claims checked: gitops-question-lab

- "A tutorial is written only after a passing run." | internal/lab/content.go:21 | go test ./... (TestTutorialOnlyForAPassingFix); the button stayed disabled after step 2
- "The server runs your YAML again and refuses otherwise." | internal/lab/content.go:17 | same test
- "The reply is a stored text plus your manifests if you changed them, else your Application, and the browser receives that text before anyone passes." | cmd/server/main.go:52 | GET /api/lessons returned each reply
- "A misspelled key in the first Application document is reported." | internal/lab/app.go:73 | posted selfheal: error "field selfheal not found"
- "Sync option values are not checked, and a valid field the lab does not model, such as finalizers, is rejected too." | internal/lab/app.go:73 | posted CreateNamespace=True: no error, run not passed; posted metadata.finalizers: error
- "The server does not store your YAML or notes." | cmd/server/main.go:46 | read the handlers: no state written
- "turns five such questions into examples you can run" | internal/lab/lessons.go:139 | the list shows five questions
- "Five questions about autoscaling, pruning, manual changes, first deploy and release order" | internal/lab/lessons.go:139 | counted
- "a request whose JSON is over 64 KB is refused, at most 20 non-empty manifest documents, and at most 100 notes in a report." | internal/lab/content.go:66 | read the guards

## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy.
- The Docker image was not built.

## Pictures
pending

## Unsure
