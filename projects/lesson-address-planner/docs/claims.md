# What stands behind the README

- "16 of 22 lesson versions are hard to find." | internal/sample/site_test.go:30 | `go test -v ./internal/sample` logs 22 versions and 16 bad ones, the page shows the same
- "It sounds harmless, yet more searches are at risk than before." | internal/plan/plan_test.go:171 | `go test ./...` on a case by hand; on the sample 1,928,900 against 1,483,400
- "No searches are at risk any more." | internal/sample/site_test.go:30 | the test ships each ticket, serves and crawls the site again, and compares with the forecast
- "The limit: it knows 13 languages, and trusts the page on others." | internal/lang/lang.go:37 | seven word lists and six scripts, counted in the file
- "Two pages are copies when at least 80% of their three-word runs are shared." | internal/plan/similar.go:11 | `go test ./...`: a copy with one more word is joined, a rewrite is not
- "The app tries each combination of shipped tickets and finds the order that costs the fewest searches." | internal/plan/plan_test.go:196 | `go test ./...` compares with each possible order on five random sites
- "It cannot say which address an engine will really choose, or whether an answer will cite it." | internal/plan/plan.go:329 | a limit: the code reads tags, robots.txt, the sitemap and text only
