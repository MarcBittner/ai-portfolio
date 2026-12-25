# Claims

- "A model's note is checked for digits." | app/jobs/attendance_note_job.rb:19 | read compose(); local run without a model showed the template
- "One line of the reply is kept unless it is empty, holds a run of the digits 0 to 9 that the attendance facts lack, or passes 300 characters." | app/jobs/attendance_note_job.rb:21 | read compose()
- "Code raises the flags and approval waits for them." | app/models/enrollment.rb:38 | local: approve Priya Raman refused "R3, R4 still open"
- "A payment key credits once." | app/models/ledger_entry.rb:9 | local: same key and amount gave "Replay recognised"
- "Audit entries are chained with SHA-256." | app/models/audit_event.rb:19 | local audit page "intact"; test "audit chain is intact and detects edits" passed
- "Open Theo Lindqvist and type a reason of 12 letters or more: the waive button turns on." | app/javascript/controllers/reason_controller.js:9 | local: disabled before, enabled after typing; live: disabled before typing
- "R1 full cohort, R2 age band, R3 records missing, R4 unpaid balance." | app/services/policy.rb:5 | local: R1 to R4 shown on the applications

## Not run

- Steps that change data were run on a local copy only, because the live demo has no reset. On the live address the pages were read and Theo Lindqvist was opened.
- A model endpoint.

## Pictures

- pending

## Unsure

- none
