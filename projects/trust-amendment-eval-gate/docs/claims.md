# What was run to check the README

- "It scores 10 of 11 against 7 for the shipped version, and is still blocked: one successor trustee that was right is now wrong." | rules_test.go:39 | By hand: latest mention misses Hollis age, Adeyemi age, Marrow protector and Quillen age, 11 - 4 = 7. A misses only Vance trustee, 10. go test, and pressed in Chromium
- "It can ship: 10 of 11 right, 1 sent to a person, 0 newly wrong." | rules_test.go:53 | go test, and pressed in Chromium
- "The age at the top changes from 35 to 30." | rules_test.go:32 | By hand: the Third Amendment revokes the Second (35), so the First (30) holds. Pressed in Chromium
- "The suite grows to 12 cases." | server_test.go:51 | go test, 11 seed cases and 1 correction; pressed in Chromium
- "Press Run suite on candidate A again: it now breaks two of them." | server_test.go:56 | go test: adeyemi/trustee and vance/trustee; pressed in Chromium
- "They do not judge whether later wording replaced the paragraph, and the page cannot change a case already in the suite." | store.go:134 | Sent a different value for a seeded case: 409. go test, two corrections at once
