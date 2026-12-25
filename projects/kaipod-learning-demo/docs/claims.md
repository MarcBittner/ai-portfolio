# Claims

- "Start it as in Run it and open the page." | app/controllers/enrollments_controller.rb:10 | local start: the first flagged application was open with R1 and R3
- "Press it again right away: it creates none." | app/jobs/monthly_invoice_job.rb:13 | invoice job run twice: second run "0 charges created, 10 already existed", no new ledger rows
- "Code decides approvals and promotions." | app/services/waitlist.rb:74 | read every caller of the model: only PromotionNoticeJob and AttendanceNoteJob
- "Approving from the review page is refused on the server while a rule is open." | app/models/enrollment.rb:36 | forged POST approve in the browser: 422 "Sign-off blocked: R1, R3 still open", audit row written; Enroll form seated a child of a family owing money
- "One withdrawal fills one seat." | app/services/waitlist.rb:55 | withdraw called twice on one enrolment: true then false
- "Each audit row is chained to the one before it." | app/models/audit_event.rb:22 | edited the first row's detail: intact false; destroyed the newest row: intact true
- "A repeated payment key credits nothing twice." | app/models/ledger_entry.rb:9 | same key and amount posted twice: second is a replay; other amount: "already used for a different amount or family"
- "The age and balance rules can be waived with a written reason of 12 characters or more." | app/models/enrollment.rb:63 | waive R2 with "short" refused; with a long reason approved; waive R1 refused

## Not run

- The two `docker run -p` lines the app ran in a Ruby 3.3 container sharing the network of postgres:17 and redis:7 containers. The other commands ran there; tests: 37 runs, 0 failures.
- A live model gateway.

## Pictures

Pending.

## Unsure

None.
