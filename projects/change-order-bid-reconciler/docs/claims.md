# Claims

- "The model proposes two things." | lib/reader.ts:82 | prompt asks for code and quantity; live demo read by a model
- "The quantity must be written in the note." | lib/reader.ts:47 | "add fourteen outlets" refused; npm test discards 580
- "A rules reader is the fallback." | lib/reader.ts:99 | live demo: No quantity said rules, because the model's reading failed the check
- "A new change order waits for a person." | app/api/change-orders/[id]/route.ts:12 | logged one, pending until Approve; short reason refused
- "A rejection needs a reason of at least five characters." | app/api/change-orders/[id]/route.ts:10 | POST with reason "no" answered "Say why you are rejecting it."
- "Press Reset sample job." | lib/seed.ts:15 | live demo
- "The drywall line shows 58 sheets over the bid." | lib/seed.ts:9 | live demo after reset
- "Statuses: a line is over, awaiting approval when pending orders cover the excess, near the limit from nine tenths of what is authorized, or on bid." | lib/reconcile.ts:40 | read; npm test
- "A note is cut at 500 characters." | lib/http.ts:8 | read

## Not run

- none

## Unsure

- none

## Pictures

- pending
