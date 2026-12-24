# Claims and how they were checked

Each line: the sentence, the code behind it, and what was run.

- "15 of 20 people could open files that are closed to them today, and 2 people lose files they work with." | src/accesscheck/engine.py | `pytest tests/test_app.py -k guided_path`; by hand: 20 people less 3 directors and 3 in finance are 14 for payroll, and Dale Mercer is the 15th
- "A deny entry keeps Dale Mercer out today, and it would be gone." | src/accesscheck/engine.py | `pytest tests/test_app.py -k why_a_person`
- "After the move the assistant tells Dale that the survey team closes." | src/accesscheck/answer.py | `pytest tests/test_app.py -k answers_follow_access`
- "For each right, the first entry that names it decides." | src/accesscheck/engine.py | `pytest tests/test_rules.py -k windows_allows`; the order of entries is in Microsoft's page on icacls
- "The model gets only files the person can open." | src/accesscheck/main.py | `pytest tests/test_app.py -k never_gets_a_closed_file`
- "Each sentence must name its file. Each number, and each name from the people list, must be in that file." | src/accesscheck/answer.py | `pytest tests/test_app.py -k wrong_model_answer`
- "Fixed rules then pick the sentences that share the most words with the question." | src/accesscheck/answer.py | `pytest tests/test_app.py -k "answers_follow or broken_model"`
- "Each allow entry becomes Read, Contribute or Full Control." | src/accesscheck/engine.py | `pytest tests/test_rules.py -k straight_copy`; Microsoft's page on its migration tool names these three and says that deny is not saved
- "It never names a single person, and it compares its own result with today's access." | src/accesscheck/engine.py | `pytest tests/test_rules.py -k "planned_groups or nobody_is_named"`
- "It stops before it changes a permission if a group is missing, or if a new group is already there with other members." | src/accesscheck/script.py | run in PowerShell in a container against stand-in PnP commands: first run, second run, a missing group, a group with another member
- "It ran in PowerShell against stand-in commands, not against a real Microsoft 365 tenant." | src/accesscheck/script.py | the names of commands and parameters were compared with the PnP documentation; the sign-in name of an Entra group (c:0t.c) is not in those pages and was not tried on a tenant
- "A confidential file that nine of ten people or more can open." | src/accesscheck/engine.py | `pytest tests/test_rules.py -k open_to_all`
- "3,000 people and 600 folders with permissions of their own." | src/accesscheck/engine.py | a listing of 20,000 folders, 590 with their own permissions, and 3,000 people was checked in the container with 128 MB
- "At most 60 model calls an hour." | src/accesscheck/answer.py | `pytest tests/test_app.py -k hourly`
