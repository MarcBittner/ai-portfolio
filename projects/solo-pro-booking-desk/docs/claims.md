# Claims

- "Exclusion constraints stop one groomer, van or table holding two visits at once." | src/prodesk/schema.sql:19 | pytest 15 passed against PostgreSQL 16 with btree_gist; cancelled bookings are excluded from the constraint
- "Two bookings at the same hour can still both succeed, with different groomers and equipment." | src/prodesk/schedule.py:30 | read open_slots
- "Each payment's ledger lines add to zero." | src/prodesk/db.py:25 | live: "Books balance to the cent: Yes"; pytest double tap
- "The webhook address refuses a bad signature, and events are remembered by id." | src/prodesk/api.py:209 | live Resend webhook: delivered 2 times, ledger unchanged
- "Card risk is a short list of rules with points: review from 40, block from 70." | src/prodesk/rules.py:37 | live: 40 held, 85 blocked
- "A check catches some changed amounts and times, not all, so read it first." | src/prodesk/rules.py:98 | reword_problem passed a changed date and pm for am
- "Waiting list offers are sent without a press." | src/prodesk/api.py:185 | read offer_to_waitlist, called from cancel
- "it needs 3 months of card history, an average of $1,500 a month over 90 days and disputes at or under 1%" | src/prodesk/rules.py:52 | live offer: 6 months, $2,540, 0.4%
- "A sales drop can halve it." | src/prodesk/rules.py:66 | read
- "Six clients" | src/prodesk/db.py:48 | read seed
- "You see four results and a calendar download." | src/prodesk/api.py:130 | live: four booked and "Add all to my calendar"

## Not run

- `export DATABASE_URL=postgresql://postgres:postgres@localhost:5432/postgres`: tests ran against a local PostgreSQL 16 over a socket
- `python -m prodesk` answered /health and the page on this machine; the steps were walked on the live demo

## Pictures

pending
