# Claims

- "A missing script is reported." | src/preflight/report.py:77 | live: update_server_record was "do not connect", and "needs a gate" once the script was added
- "The limit: it cannot list a rule that was never put into the export." | src/preflight/report.py:96 | a limit
- "The prediction is compared with a run." | src/preflight/api.py:148 | live: Predicted and happened showed 14 and 14, then 15 and 15
- "An approval holds what the person saw." | src/preflight/gate.py:158 | live: Link one more ticket, then Approve: "approved for 14 tickets, now 15"
- "Data policies first, the gate second." | src/preflight/report.py:40 | advice; the Data policies button downloads the list
- "A table shows six tools, and the line above it says that 2 of 6 can do something your people are not allowed to do on the form." | src/preflight/sample/tools.json:1 | live walk
- "Under **Predicted and happened**, 14 records change and 14 e-mails go out." | src/preflight/sample/records.json:1 | live walk
- "Uploads are read in memory and not kept, with 5 MB for the update set." | src/preflight/exportxml.py:8 | live /api/info: update_set_mb 5.0; tests/test_hostile.py

## Run
Live address (agent-write-preflight.demo.tanglement.ai, same app as the .dev one): Try it steps 1 to 5 with a model acting. Local: venv install, web build, pytest 175 passed, `preflight check` on the sample files.

## Not run
`preflight gate` against an instance. The Claude API path against the live API.

## Pictures
Pending.
