# What stands behind the README's figures and absolute sentences

- "43 solutions were applied to Kubernetes 1.31.4 and graded there with the same commands, and 449 of 449 verdicts were the same." | cmd/realcheck/main.go:179 | `go run ./cmd/realcheck` on k3s, record in src/graderaudit/web/cluster-check.json, checked by tests/test_main.py:30. Earlier runs showed differences, and the model was corrected until none was left
- "One extra dash in that solution opens the database to the whole namespace, and the four checks still pass." | internal/audit/audit_test.go:52 | go test, a browser walk and the real cluster
- "Do the same with the other two points until the page says Ready to use." | internal/audit/audit_test.go:97 | go test and a browser walk at 1360 and 390 px
- "It must judge the solutions that prove the fault correctly, or the page describes the fault without a change." | internal/audit/audit.go:462 | go test, `TestOfferedChangesLeadToAReadyTask` and `TestOtherFindings`
- "200,000 characters for each text, and 30 seconds for an audit." | internal/audit/audit.go:83, src/graderaudit/web/app.js:4 | 3,000 pasted deployments are refused, 300 took 4 seconds
