# Claims

- "The findings come from code." | src/sre_pairing/incident.py:65 | ran analyse() on all five scenarios and both analysers on every sample with no gateway
- "The summary sentence is screened." | src/sre_pairing/incident.py:130 | read _summary_ok; a sentence with "twelve" passed
- "A sentence is replaced by a template if it has a digit, is under 20 or over 260 characters, or lacks the letters that start the service name." | src/sre_pairing/incident.py:130 | read; pytest
- "A look first pick must name a real finding." | src/sre_pairing/narrate.py:29 | read; pytest (21 passed)
- "The result does not need the model." | src/sre_pairing/model.py:35 | read; pytest; local run with no gateway
- "A page needs a burn rate of 14.4 over both 5 and 60 minutes." | src/sre_pairing/incident.py:9 | read
- "and above 1%." | src/sre_pairing/incident.py:34 | read
- "Releases freeze under 25% of the error budget, and the spend before each incident is assumed." | src/sre_pairing/incident.py:10 | read
- "up to six findings, each cut to 110 characters, not the whole paste" | src/sre_pairing/narrate.py:18 | read
- "five seeded scenarios" | src/sre_pairing/scenarios.py:8 | ran listing()

## Not run
none: the Try it steps were walked on the live address and on a local server.

## Pictures
pending

## Unsure
none
