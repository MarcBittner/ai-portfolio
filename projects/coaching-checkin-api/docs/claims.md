# Claims

- "A model draft has to pass a code check." | internal/coach/draft.go:53 | stand-in gateway: a draft quoting "5 hours" was rejected; "take five units of your tablets" and "stop your pills" passed, which is the stated limit
- "The template stands in when the model fails." | internal/coach/draft.go:73 | no gateway: "No language model is configured"; stand-in replying a JSON list: "did not answer"; rejected draft: template with the reason
- "The queue is one query." | internal/coach/queue.go:83 | read the SQL; go test with DATABASE_URL compared both versions and passed
- "A retried check-in is not stored twice." | internal/coach/api.go:132 | same key and values: replayed true; same key, other values: 409; no key: saved again over the same day
- "A reading that was stored is not stored again." | internal/coach/imports.go:119 | sent one row, then the same member, kind and time with another value: loaded 0, duplicates 1
- "Coach queue lists about 50 of the 200 members, highest score first, with the reasons for each." | internal/coach/queue.go:65 | pressed Reset sample data: 53 members need a coach
- "You see 601 database queries against 1, both timings, whether the results match, and PostgreSQL's query plan." | internal/coach/coach_test.go:102 | pressed Compare both: 601 and 1, Same result Yes, plan shown
- "Queue rules: no check-in for 3 days or more; glucose averaging over 140 mg/dL this week; average sleep down by about an hour or more; steps under 70% of before." | internal/coach/queue.go:52 | read the thresholds; TestFlags passed

## Not run

- The live address: this session's network refuses the host. The Try it steps were run with a browser against the program built here and a local PostgreSQL 16.
- `docker build` and `docker run`: no container engine was used.

## Pictures

Pending, added by a script.

## Unsure

Nothing.
