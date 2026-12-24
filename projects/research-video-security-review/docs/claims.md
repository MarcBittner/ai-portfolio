# Claims

- "Code decides the findings." | src/rvsr/review.py:29 | review() on the sample designs; no model call in it
- "Text patterns, with a fixed severity for each risk, decide the gaps and verdict." | src/rvsr/review.py:43 | POST /api/review; findings are returned before any model job
- "The limit is the patterns: a risk or control in unusual words is missed." | src/rvsr/review.py:33 | review("Videos of people go to a file server that everyone can read.") returned no known risk pattern
- "A finding shows its evidence." | src/rvsr/review.py:37 | live review of the first sample showed "Opened by" on each gap and "Control stated" on the hardened one
- "Some \"no\" wording is caught." | src/rvsr/review.py:11 | "there is no rate limit" left T05 open; "Rate limit: no." closed it
- "The model's note is checked." | src/rvsr/review.py:77 | verify_narration: "Fix [T12] first." and "Fix [T01], 40 users." rejected; "Fix [T01] and forty more." passed
- "A fix comes with a detection." | src/rvsr/data/threats.json:21 | live review showed Fix and Detection on each open gap
- "**A control counts anywhere:** a matching sentence closes the gap even if it is about another part of the system." | src/rvsr/review.py:34 | review("Recordings are stored in an S3 bucket. The logs are encrypted at rest.") closed T03

## Not run

- Nothing. Try it steps were run on the live address, and the Run it commands in a copy of the folder.

## Pictures

- Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
