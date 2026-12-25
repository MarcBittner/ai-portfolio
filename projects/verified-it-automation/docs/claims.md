# Claims, for the reviewer

- "**A step counts when the read-back shows it.**" | src/itauto/engine.py:185 | live: with the Slack fault ticked the first try was read back as not changed
- "**Admin words in chat change no access.**" | src/itauto/intake.py:11 | live: the admin request was handed to a person with no changes
- "**The model picks a request type, code decides.**" | src/itauto/intake.py:51 | read read(); 16 tests pass, including the model override
- "**Granting a production role waits for approval.**" | src/itauto/engine.py:228 | live: Priya Raman's production role waited; approved by Ada Mwangi
- "A licence idle for more than 60 days can be taken back." | src/itauto/engine.py:11 | read IDLE_LIMIT
- "Six sample requests, and a box to ask as an employee" | src/itauto/api.py:14 | live page
- "Three faults: a rate limit, a silent failure and an offline device manager" | src/itauto/engine.py:12 | live page

## Not run
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
