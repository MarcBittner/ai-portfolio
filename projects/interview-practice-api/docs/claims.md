# What backs the README

For the reviewer. Each line: the sentence, where the code does it, what was run on a local copy and what came out.

- "Another learner's session looks as if it does not exist." | projects/interview-practice-api/src/practice_api/core.py:230 | Read and answered a session of the first learner as the second learner, reviewer and admin: 404 each time, same text as for a missing one. A wrong pass gets 401.
- "The right answer is held back until the learner answers." | projects/interview-practice-api/src/practice_api/core.py:157 | Looked for the answer key in search results, a single question and a new session: not there. After answering it is. Break attempt: the reply to an admin who adds a question holds it, so the README says so.
- "A second answer to the same item is refused." | projects/interview-practice-api/src/practice_api/core.py:255 | Second answer over the web: 409. Break attempt: six threads answering one item at the same moment, 60 rounds: more than one answer was accepted in 58 of them, so the README names this gap.
- "Progress is worked out in the background." | projects/interview-practice-api/src/practice_api/jobs.py:62 | Answered: job queued, then done, attempts up by one. Four quick answers shared jobs and the count was right 1.5 seconds later. test_job_retry_backoff_then_failure_without_sleeping shows three tries.
- "The next answer then does not start a new one for that learner." | projects/interview-practice-api/src/practice_api/jobs.py:24 | Took a job as the worker does, did not finish it, then answered again: the new answer was attached to the stuck job and nothing was left to run.
- "Repeat searches come from memory for 30 seconds." | projects/interview-practice-api/src/practice_api/cache.py:11 | Second press: "cache: hit", no database query. Word search: "cache: bypass". Added a question as admin: 3 stored lists cleared.
- "The reply is 404, "session not found"." | projects/interview-practice-api/src/practice_api/core.py:230 | Pressed the button: HTTP 404 with that text.
- "Offers nine sample requests, allowed and refused, and shows the reply to each" | projects/interview-practice-api/src/practice_api/static/index.html:1 | Pressed all nine: 404, 403, 201, 422, 422, 403, 200, 403, 200.
- "Only an admin adds questions." | projects/interview-practice-api/src/practice_api/api.py:224 | Learner: 403. Admin: 201.

## Not run

- The live address: this session's network refuses the host. All five steps were done on a local copy in a real browser.

## Pictures

- docs/main.webp and docs/after.webp: pending, taken later by the script.

## Unsure

- Nothing left in the README.
