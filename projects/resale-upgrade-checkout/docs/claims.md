# Claims

Tests (12 xUnit, 2 Vitest) run in the .NET 8 SDK container; the Try it steps on the live address.

- "**A purchase captures money after the seat is confirmed.**" | src/ResaleDesk.Api/Market.cs:151 | live timeline: authorize, confirm, capture
- "**A partner that stays silent leaves the order pending.**" | src/ResaleDesk.Api/Market.cs:143 | live: pending, then captured on reconcile
- "**One seat gets one listing.**" | src/ResaleDesk.Api/Feeds.cs:59 | live list: five records kept off sale with reasons
- "**A repeated idempotency key returns the same order.**" | src/ResaleDesk.Api/Market.cs:92 | live: double click made one order
- "**The hold is what prevents the oversell.**" | src/ResaleDesk.Api/Rush.cs:40 | live: 0 sold twice with the hold, 40 without
- "500 fans, 40 seats and no seat sold twice." | src/ResaleDesk.Api/Rush.cs:3 | live run showed 40 tickets, 0 sold twice
- "You pay $145.00, and seat 226-K-12 goes back on sale." | src/ResaleDesk.Api/Upgrades.cs:42 | live timeline showed both
- "The order turns confirmed and $119.00 is captured." | src/ResaleDesk.Api/Market.cs:156 | live timeline
- "**Upgrade price:** the seat's price, raised by a fixed factor for its area and lowered in the last day before the show, rounded to a dollar, less what you paid, and at least $5." | src/ResaleDesk.Api/Upgrades.cs:15 | read

## Not run

- None.

## Pictures

- pending

## Unsure

- None.
