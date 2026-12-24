# Claims and how they were checked

Each line: the sentence, the code behind it, and what was run.

- "If the permissions are copied, 15 of 20 people could open files that are closed to them today, and 2 people would lose access they have today." | src/accesscheck/engine.py:320 | `pytest tests/test_app.py -k guided_path`; by hand: 20 people less 3 directors and 3 in finance are 14 for payroll, and Dale Mercer is the 15th; the server group has 3 members, one of them is also in GG-Projects, so 2 lose access
- "A deny entry keeps Dale Mercer out today, and it would be gone." | src/accesscheck/engine.py:252 | `pytest tests/test_app.py -k why_a_person`
- "After the move the imitated assistant tells Dale that the survey team closes." | src/accesscheck/answer.py:41 | `pytest tests/test_app.py -k answers_follow_access`
- "Nobody on the people list gains or loses access by accident any more, and the answer to Dale is the same as today." | src/accesscheck/engine.py:175 | `pytest tests/test_app.py -k "guided_path or answers_follow"`
- "One question is left for the owner of the staff reviews: they are open to everybody." | src/accesscheck/engine.py:295 | `pytest tests/test_app.py -k guided_path`
- "Access is worked out by code, not by a model." | src/accesscheck/engine.py:57 | `pytest tests/test_rules.py -k windows_allows`; no model is called in this file
- "`engine.py` reads the entries in the order Windows does: for each right, the first entry that names it decides." | src/accesscheck/engine.py:57 | `pytest tests/test_rules.py -k windows_allows`; the order of entries is in Microsoft's page on icacls
- "The model gets only files the person can open." | src/accesscheck/engine.py:338 | `pytest tests/test_app.py -k never_gets_a_closed_file`
- "Each sentence must name its file. Each number, and each full name from the people list, must be in that file." | src/accesscheck/answer.py:50 | `pytest tests/test_app.py -k wrong_model_answer`
- "The answer is then quoted, not written: fixed rules pick the sentences that share the most words with the question." | src/accesscheck/answer.py:41 | `pytest tests/test_app.py -k "answers_follow or broken_model"`; in the browser with no model set and with an address that does not answer
- "each allow entry becomes Read, Contribute or Full Control." | src/accesscheck/engine.py:165 | `pytest tests/test_rules.py -k straight_copy`; Microsoft's page on its migration tool names these three and says that deny is not saved
- "The plan uses domain groups whose listed members all may have the access. A group with a member who is not on the people list is left out." | src/accesscheck/engine.py:182 | `pytest tests/test_rules.py -k "group_that_fits or nobody_listed"`
- "It gives rights to groups, not to single people, and it compares its own result with today's access." | src/accesscheck/engine.py:175 | `pytest tests/test_rules.py -k "planned_groups or nobody_is_named"`; one person left over gets a group of one
- "It stops before it changes a permission if a group is missing, or if a new group is already there with other members." | src/accesscheck/script.py:32 | run in PowerShell in a container against stand-in PnP commands: first run, second run, a missing group, a group with another member
- "It ran in PowerShell against stand-in commands for the sample and for a new group of 45, not against a real Microsoft 365 tenant." | src/accesscheck/script.py:36 | both scripts ran in PowerShell; the stand-in refuses more than 20 members at creation, and the group ended with 45; the sign-in name of an Entra group (c:0t.c) was not tried on a tenant
- "a confidential file that nine of ten people or more can open." | src/accesscheck/engine.py:9 | `pytest tests/test_rules.py -k open_to_all`
- "With a model set up, a question sends the text of up to three files to it." | src/accesscheck/answer.py:38 | read in the code; the test for a closed file looks at what is sent
- "At most 60 model calls an hour." | src/accesscheck/answer.py:12 | `pytest tests/test_app.py -k hourly`; the count starts again with the server
- "3,000 people and 600 folders with permissions of their own." | src/accesscheck/engine.py:10 | a listing of 20,000 folders, 590 with their own permissions, and 3,000 people was checked in the container with 128 MB and a quarter of a processor: about 3 seconds, 53 MB in use afterwards
