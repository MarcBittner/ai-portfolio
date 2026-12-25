# Claims checked for the README

- "The time is claimed before the calendar is called." | src/server/tours.ts:79 | live app: "Let another buyer take this time first" then "Book tour" was refused with three open times; npm test
- "A repeated press does not make a second tour." | src/web/Booking.tsx:29 | live app: second press answered "Already booked, nothing new was created"
- "A calendar outage keeps the booking." | src/server/calendar.ts:3 | live app: "Take it down", booking held, "Healthy", confirmed after 5 tries
- "The model's reply is trimmed before use." | src/server/search.ts:113 | read readQuery and cleanFilters; npm test covers an invented limit
- "Problems show up as alerts." | src/server/ops.ts:12 | live app: waiting alert seen while down, gone after "Healthy"; slow and error alerts read in code

## Not run

- npm start locally; the build and tests were run, and the Try it steps were walked on the live address.

## Pictures

Pending; to be taken from the live address.

## Unsure

Nothing.
