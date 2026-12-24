# Claims and what backs them

Each line quotes a sentence of the README, names the code, and says what was run.

- "A rerun on worker 2.15.0 charges 63 merchants a second time." | sample/sample_test.go:51 | `go test ./sample`. Counted a second time from the three sample files and later.json with a separate script: 63, USD 5,750.77
- "A rerun on 2.14.3 still charges 57." | sample/sample_test.go:51 | `go test ./sample`. The same separate script gives 57
- "The recovery plan charges none twice." | sample/sample_test.go:51 | `go test ./sample`, third outcome is 0
- "Leave **Kill the worker at step** ticked at 40 and press **Run recovery**." | sample/sample_test.go:55 | pressed in a browser at 1360 and 390 px, the page answers "Worker killed at step 40 of 164"
- "39 finished steps are skipped and one is sent again under the same key, so no money moves twice." | sample/sample_test.go:62 | `go test ./sample`, and pressed in a browser
- "The answer: 3 refunds, 7 ledger corrections and 2 charges." | sample/sample_test.go:72 | `go test ./sample`
- "Only the 4 invoices that need a person are left." | sample/sample_test.go:72 | `go test ./sample`, and pressed in a browser: "4 invoices still need a person"
- "The processor has forgotten the old keys, so 17 invoices move from asking again to waiting, and 3 to one new charge." | sample/sample_test.go:110 | `go test ./sample`
- "**A key is trusted only while it lives.** A retry must repeat the one key that was used, with the same amount, at least 30 minutes before the processor forgets it." | internal/recovery/safety_test.go:138 | `go test ./internal/recovery` with 31, 30 and 29 minutes left
- "**The recovery can crash too.** A step is marked done only after the ledger is written." | internal/recovery/safety_test.go:55 | `go test ./internal/recovery`. The test failed before the order was corrected
- "Tests kill it at each step and expect the same money at the end." | internal/recovery/desk_test.go:120 | `go test ./internal/recovery`. internal/recovery/safety_test.go:25 also cuts the journal after each line
- "Without sign-in, anyone can press it." | internal/recovery/desk.go:336 | read the code: no identity is asked for
- "The Go service keeps the last 8 price answers in memory." | internal/rating/client.go:136 | read the code
- "Limits: 5,000 invoices, 6 MB." | internal/recovery/parse.go:18 | sent 5,000 invoices (answered) and 5,001 (refused by name). The 6 MB limit is in `TestBrokenRequests`
- "`script/sample.rb` builds 412 invoices from a fixed seed." | script/sample.rb:25 | `bundle exec rake test` compares the script's output with the files
