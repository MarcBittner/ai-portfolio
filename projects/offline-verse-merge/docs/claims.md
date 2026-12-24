# Claims and where they are proved

One line for each absolute sentence and each computed number in the README.

- "Two rewordings of one verse go to a person, even when they touch different words." | internal/merge/merge.go:128 | `go test ./internal/merge -run TestVerseRule`, case "both reworded one verse"
- "A missing verse is kept." | internal/merge/property_test.go:38 | `go test ./internal/merge -run 'TestVerseRule|TestNoWorkIsLost'`
- "When a file breaks off inside a verse or heading, a person is asked." | internal/merge/cut_test.go:28 | `go test ./internal/merge -run Cut`: failed before the rule, passes now
- "The limit: a reworded last verse of the book, cut short, looks like an edit and is taken." | internal/merge/cut_test.go:74 | Cutting verse 22 after rewording it: the half sentence was taken, so the README says so
- "A device that lost the answer gets the first receipt back." | internal/api/api_test.go:217 | `go test ./internal/api -run TestSendingTwiceMergesOnce`, and **Send again** in the browser after a container restart
- "New words lose the check, and the old words get it back." | internal/store/store.go:212 | The checksum covers label, heading and words; `go test ./internal/api -run TestTheWholeWay` reads the dropped checks
- "The link drops after three pieces, and the text stays at revision 13." | internal/api/web/app.js:405 | Pressed in the browser: 1536 of 2381 bytes sent (3 x 512), text at revision 13
- "Verse 1:12 is taken, 1:21 and 1:22 stay although the file lacks them, and two passages wait for a person." | internal/api/api_test.go:117 | `go test ./internal/api -run TestTheWholeWay`, and worked out by hand from the two files
- "Seven verses have new words." | internal/api/api_test.go:117 | By hand: 1:2, 1:5, 1:8-9, 1:12, 1:16, 1:19, 1:20, with 8-9 as one joined verse; the test expects the same list
- "Tests: one test merges 5,000 random pairs of edits and checks that no verse vanishes or repeats." | internal/merge/property_test.go:38 | `go test ./internal/merge -run TestNoWorkIsLost`
- "Another cuts a file at each byte and checks that no half sentence gets in, apart from the limit named above." | internal/merge/cut_test.go:74 | `go test ./internal/merge -run TestNoCut -v`: 2441 cuts merged, 55 refused as unreadable
- "Texts under Your own files are never stored." | internal/api/api.go:284 | Read the handler: it makes no call to the store
- "The oldest copy goes sooner when 200 are in use." | internal/store/store.go:36 | `go test ./internal/api -run TestOldVisitorsMakeRoom`
