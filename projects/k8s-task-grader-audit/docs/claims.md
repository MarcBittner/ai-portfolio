# What stands behind the README's figures and absolute sentences

- "45 solutions were applied to Kubernetes 1.31.4 and graded there with the same commands, and 472 of 472 verdicts were the same." | cmd/realcheck/main.go:84 | `go run ./cmd/realcheck` on k3s, record in src/graderaudit/web/cluster-check.json, checked by tests/test_main.py:30. Run again after the last change to the checker. By hand: 9 x 7 and 8 x 5 and 11 x 7 for the samples, 17 x 16 for the awkward cases, 20 early runs, together 472
- "One extra dash in that solution opens the database to the whole namespace, and the four checks still pass." | internal/audit/audit_test.go:52 | go test, a browser walk and the real cluster
- "Do the same with the other two points until the page says Ready to use." | internal/audit/audit_test.go:97 | go test and a browser walk at 1360 and 390 px
- "It must judge the solutions that prove the fault correctly, or the page describes the fault without a change." | internal/audit/audit.go:460 | go test, `TestOfferedChangesLeadToAReadyTask` and `TestOtherFindings`
- "200,000 characters for each text, and 30 seconds for an audit." | internal/audit/audit.go:84, src/graderaudit/web/app.js:4 | a text of 250,000 characters is refused; 300 and 900 more deployments in the start state gave a verdict in the browser within the 30 seconds
