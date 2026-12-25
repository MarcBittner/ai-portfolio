# Claims

"PGlite run" means: this code on PGlite (PostgreSQL in WebAssembly) through a scratch shim that is not in the repository. The shim replaces the socket address, runs each user transaction under `set local role app_user` instead of logging in as that role, lets one transaction use the database at a time, and turns off prepared statements. "Live" means the public address.

## Bold claims

- "Case type, filing date, conflict flag and score come from code." | src/intake_desk/agent.py:51 | PGlite run: POST /api/leads/{id}/agent with no model gateway set returned case type, filing date, conflict and score
- "Limit: a lead typed into New inbound lead has no incident date or opposing party, so it gets no filing date or conflict flag." | src/intake_desk/agent.py:179 | PGlite run: created a lead naming a listed party and a date in the message, ran the agent: flagged false, deadline null
- "The current draft also goes to the model, unredacted." | src/intake_desk/draft.py:133 | read the prompt construction; not run with an edited draft
- "A model rewrite must pass code checks." | src/intake_desk/agent.py:100 | tests/test_agent.py model draft tests, passed; live, one Ask the model to rewrite was refused for a digit group
- "It is refused if it drops the name placeholder, uses digits outside the supplied facts and passage numbers, includes a dollar sign or certain promise words, matches an identifier pattern once the firm's own phone number is removed, or is outside 60 to 1100 characters." | src/intake_desk/draft.py:105 | test_model_draft_validation passed; draft.validate called on a guarantee, an email address and a wrong figure, each refused; length branch read only
- "Limit: a wrong month name or an amount written in words can pass." | src/intake_desk/draft.py:114 | draft.validate returned no problems for "March 28, 2027" against a February date and for "twenty thousand dollars"
- "Row-level security separates the firms." | src/intake_desk/migrations/0002_identity_rls.sql:88 | 16 of 16 probes passed live and in the PGlite run; another firm's lead returned 0 rows
- "The API signs the chosen user's id, a database function checks the signature, and policies limit rows to that user's firm." | src/intake_desk/migrations/0002_identity_rls.sql:11 | test_forged_token_has_no_identity passed in the PGlite run
- "Limit: anyone can pick any user, and Eval, Traces and the Start here totals cover all firms." | src/intake_desk/api.py:190 | PGlite run: /api/eval and /api/traces answered 200 with no user; eval listed another firm's messages

- "The client's message goes through redaction before the model sees it." | src/intake_desk/agent.py:98 | tests/test_agent.py test_injected_instruction_never_reaches_model passed
- "Code swaps out common forms of email address, Social Security number, phone number, reference code, street address and the sender's name." | src/intake_desk/redact.py:6 | tests/test_agent.py test_redaction_removes_identifiers passed; a second reader got unusual forms through, the stated limit
- "A trigger refuses a normal approval while a conflict flag is open." | src/intake_desk/migrations/0003_audit_and_guards.sql:42 | approve gave 409 live and locally; direct database writes can get around it, the stated limit
- "Another stops intake staff from changing the flag from flagged to cleared." | src/intake_desk/migrations/0003_audit_and_guards.sql:30 | intake Clear conflict got 403, admin cleared it

## Numbers

- "The probes show "16 of 16 passed"." | src/intake_desk/probes.py:46 | live and PGlite run: Isolation showed 16 of 16 passed
- "Scores rules and search on 360 labelled synthetic messages" | src/intake_desk/evalrun.py:10 | live Eval showed 360 messages
- "Data: each start builds 3 firms, 9 users, 3,012 leads and 301,200 touchpoints, then approves some drafts itself." | src/intake_desk/seed.py:206 | PGlite run: Performance showed 301,200 rows before any write; test_expand_contract_migration counted 3012 backfilled rows; outbox had rows at boot

## Other sentences

- "Needs Python 3.11 or later and PostgreSQL 15 or later." | src/intake_desk/migrations/0002_identity_rls.sql:94 | read: security_invoker views need version 15; not tried on 14

- "Shared state: read-only users can also run the migration buttons." | src/intake_desk/api.py:394 | PGlite run: POST apply and rollback of 5 as the viewer both returned 200
- "The hash omits the actor's name and time." | src/intake_desk/migrations/0003_audit_and_guards.sql:10 | PGlite run: changed actor_name and at with triggers off; the chain still verified
- "External database: without local server programs, setting DATABASE_URL makes startup drop that database's public and app schemas." | src/intake_desk/pg.py:69 | the PGlite run takes this path; drop statements read in the code

## Ran

- `pip install -e ".[dev]"` and `./run.sh lint` in a copy of the project: both passed.
- Tests: 26 passed on PGlite through the shim. This is not a real PostgreSQL server.
- Try it, live, signed in as the Mesa firm's users (same buttons; chosen so the first firm's guided leads stay untouched): all five steps. Migration 0004 was applied and rolled back.
- Try it, PGlite run, as the default firm's users: all five steps.

## Not run

- Later, a second reader ran `./run.sh serve` and the tests (26 passed) on PostgreSQL 16 as the postgres user. The two lines below describe the first run.

- `./run.sh serve` and `./run.sh test` as printed: run as root, the server setup step (initdb) failed, so serve did not start and test gave 4 passed, 22 errors. No other user was available.
- Migration timing under concurrent load on PGlite means nothing, because the shim runs one transaction at a time; only the live run exercised it.
- The model rewrite: one live call, refused by the checks. No accepted rewrite seen from a real model.

## Pictures

- Pending. main.webp: a lead with redacted message, rule results and draft. after.webp: the "Approval is blocked" box on the conflict lead.

## Unsure

- Nothing kept in the README beyond the limits noted above.
