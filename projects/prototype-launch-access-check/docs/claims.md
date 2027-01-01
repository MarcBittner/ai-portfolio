# Claims and where they are backed

- "Read **Do not ship**: 33 of 78 promises are broken." | web/test/sample.test.ts:31 | test/sample.test.ts: 27 leaks and 6 locked out of 75 promises and 3 special tries
- "All 78 promises are kept." | web/test/repair.test.ts:31 | test/repair.test.ts, "keeps every promise and leaves the sound table alone"
- "13 faults close, but educators lose their own learners." | web/test/repair.test.ts:20 | test/repair.test.ts: 27 leaks before, 14 after, and learners reads locked out for educators
- "**Limits:** 60 tables and views, 45 seconds a check." | web/src/engine/run.ts:18, web/src/ui/client.ts:6 | pasted select pg_sleep(1000): stopped after 45 seconds with a message
- "The limit: two educators and one staff account try it, and writes are tried on up to 6 rows a person may touch and 6 they may not." | web/src/engine/check.ts:9 | the sample run reports requests as 4 people, the fourth is the visitor
- "The server has no route that takes data, and the page's security policy lets it connect only to its own address." | tests/test_server.py:50 | tests/test_server.py: POST, PUT, PATCH and DELETE answer 405 on four addresses
