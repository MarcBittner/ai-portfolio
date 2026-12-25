# Claims

- "The model's reading never changes the plan." | src/passsvc/parse.py:52 | fake model reply naming BAS-1, 99 GB and urgent: the plan still read AUR-2, 12 GB, routine, with three corrections listed; a reply with empty choices gave HTTP 500 (the stated limit)
- "Another mission's satellite is answered like a made-up one." | src/passsvc/parse.py:61 | as aurora, "BAS-1 5 GB by 08:00" and "ZZZ-9 5 GB by 08:00" both gave 422 "No satellite ... in this mission."; the other mission's key got 404 on a plan and empty bookings and audit
- "Booking takes a separate approve call." | src/passsvc/api.py:96 | two plans for the same request, no bookings before approval; approving the first gave 200, the second 409 "plan again"; an infeasible plan gave 409
- "Incomplete data is held." | src/passsvc/transport.py:52 | "AUR-2 needs 1 MB by 07:00" was approved and run: held, 192 of 200 segments; the 12 GB sample was delivered with 200 of 200
- "A comma inside a number is misread: "1,200 GB" is read as 200." | src/passsvc/parse.py:13 | "AUR-2 needs 1,200 GB by 07:00" came back with volume 200.0

## Not run

Every Try it step was run on the live address with a headless browser. On the live address the model checkbox gave a gateway timeout and the rules read the request. The commands under Run it were run from a copy of the folder with Python 3.11, on another port and without --reload.

## Pictures

Pending.

## Unsure

Nothing kept.
