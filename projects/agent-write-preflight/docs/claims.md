# Claims in the README and what was run

Line numbers point at README.md.

- "The sentence above it says that 2 of 6 tools can do something people are not allowed to do on the form." | README.md:18 | test_report.py::test_the_numbers_come_from_the_export; by hand: resolve_incident (Close code, Close notes) and approve_change (Approver) skip a form rule, the other four do not
- "14 other tickets close and 14 e-mails go out, as predicted." | README.md:22 | test_gate.py::test_without_the_gate...; by hand: records.json has INC0010101 to INC0010115 under INC0010023, 15 rows, one already closed; one e-mail rule per closed child
- "The approval no longer fits: "approved for 14 tickets, now 15"." | README.md:25 | test_gate.py::test_an_approval_ends_when_a_ticket_is_linked_before_the_write; walked in the container
- "The limit: it cannot list a rule that was never put into the export." | README.md:35 | a limit; report.py has_rules refuses a table with no rule at all (test_an_export_without_a_rule_for_the_table_is_never_ready)
- "The limit: the sandbox is a stand-in written for this project, so agreement with it is not agreement with ServiceNow." | README.md:38 | test_property.py, 400 random cases, and once with 6000: no unlisted, unpredicted effect
- "The gate covers what a data policy cannot say: how many records one call may touch, and who must agree." | README.md:44 | gate.py LIMITS; test_gate.py::test_the_gate_refuses_more_records_than_the_limit...
- "ServiceNow documents that UI policies apply to data entered on a form in a browser, and that data policies apply to data from every source, web services included." | README.md:57 | NOT verified: the documentation host was not reachable; the next README sentence says so
- "All three make real MCP calls." | README.md:64 | test_agents.py with stubbed Claude and gateway; test_gate.py for the script
- "The exit code is 1 when a tool fails, 2 when a file cannot be read." | README.md:66 | preflight check on the sample (1) and on broken XML (2); test_cli.py
- "Without it the table is guessed from the name, and a guess is never "ready"." | README.md:75 | test_report.py::test_a_tool_guessed_to_only_read_is_never_ready and the guessed-table tests
- "V8 through mini-racer with a limit of 2 seconds and 64 MB" | README.md:49 | a pasted endless loop and a memory hog were both stopped after about 2 s in the container; sandbox.py TIME_LIMIT, MEMORY_LIMIT
- "Uploads up to 5 MB are read in memory and not kept." | README.md:101 | test_hostile.py::test_a_visitors_file_gives_a_report_and_never_reaches_the_disk
