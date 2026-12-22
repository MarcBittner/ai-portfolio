# Design record: match and book a first therapy session

## Problem
A new member wants to know two things before committing: what a session will cost, and who can see them. Both depend on systems and rules outside the booking screen.

## Decisions
| Decision | Reason | Cost |
|---|---|---|
| State licensing filters the list and is checked again on booking | A therapist may only treat people in states where they are licensed. A ranking weight could let one through. | Members in thinly covered states see few names. |
| One adapter translates the insurer's fields into `verified`, `not_covered` or `pending` | The rest of the code never learns the insurer's format, so a second insurer is one more adapter. | Detail the screen does not use is dropped. |
| Timeouts and server errors are retried three times, "no such member" is not | Retrying a definite answer only adds delay. | An outage adds a short wait to the check. |
| An insurer outage does not block booking | Losing the member is worse than confirming cost later. | The care team must re-check pending bookings. |
| Booking requires an `Idempotency-Key` | A double click or a retried request must not create two sessions. | Clients have to send the header. |

## Before real use
A database with a unique constraint on the booked slot, sign-in, encryption and access logs for health data, a real insurer connection, and a queue that re-checks pending coverage without a person pressing a button.
