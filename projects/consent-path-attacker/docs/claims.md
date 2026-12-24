# Claims in the README, and what backs each one

Times were measured in the container with one processor and 512 MB of memory.

- "After a few seconds a card says "Open chat is on for Child B. The only yes was for Child A."" | cmd/site/main.go:46 | attack on release 2.7 in the container, four times: the first card after 4.1 to 4.5 s
- "After about half a minute the page says "This fix does not hold."" | cmd/site/main.go:46 | the fix "Check the code twice" in the container: 24 to 32 s
- "After about a minute the result says "Nothing found in this budget"." | cmd/site/main.go:46 | attack on release 2.6 in the container: 55 to 57 s, search and comparison of 30 s each at most
- "A finding is cut until no call can be left out, and must break again three times." | internal/engine/prove.go:258 | TestEveryHoleIsFoundAndItsProofIsShortest removes each call of each proof in turn
- "Two calls are sent at the same moment up to 200 times." | cmd/cpa/main.go:79 | default of --pairs
- "The limit: it stops at six calls and at the end of its time." | internal/engine/world.go:130 | default length of a sequence
- "The service has eight holes that a flag file turns on." | internal/releases/releases.go:35 | the list of holes
- "Each of the eight holes, alone, is found within a fixed number of calls." | internal/engine/engine_test.go:24 | go test -race ./internal/engine/
- "The release without holes has no finding with ten times that number." | cmd/cpa/main_test.go:37 | go test -race ./cmd/cpa/
- "The wrong fix is caught, and the right one survives 5,000 pairs." | internal/engine/engine_test.go:138 | go test -race ./internal/engine/
