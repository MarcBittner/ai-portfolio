# Claims

- "Code sets priority, owner and response times." | src/feed_desk/triage.py:19 | `python -m feed_desk.evaluate`: all cases pass
- "The model is given facts computed by code." | src/feed_desk/ai.py:12 | read the code; printed the facts for a sample
- "With no header row, file content is taken for names and sent." | src/feed_desk/validate.py:65 | headerless file put a name and a fake SSN into the facts
- "A draft showing a new number is replaced by a template." | src/feed_desk/ai.py:26 | read the code; stub gateway
- "Some identifiers in the notes column make the file P1." | src/feed_desk/validate.py:107 | live page: PHI sample P1; "SSN 123456789" passed
- "The limit: a renamed notes column is not scanned." | src/feed_desk/validate.py:103 | notes renamed to remarks with an SSN gave P2 and no identifier finding
- "Premier customers get half the time of Standard ones, rounded down to whole minutes." | src/feed_desk/triage.py:13 | Python: Premier P1 first reply 7 minutes
- "P1 is 15 minutes to a first reply and 240 to resolve." | src/feed_desk/spec.py:29 | read the table

## Not run

- Docker image: not built.

## Pictures

- pending

## Unsure

- none
