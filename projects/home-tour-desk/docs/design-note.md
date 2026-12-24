# Design note: booking when the calendar is unreliable

| Option | Good | Bad | Chosen |
|---|---|---|---|
| Call the calendar, fail the booking if it fails | Simple; the two systems agree | The visitor loses the time because of another system | No |
| Hold the time here, then sync with retries | The visitor gets an answer in under a second | The agent may see the tour late, so it needs an alert | Yes |
| Put every booking on a queue | Smooths bursts | A visitor waits to learn if the time was free; more to run | No |

Next steps if this served real traffic, in order:

1. Move tours to Postgres with a unique index on agent, day and time.
2. Store the request key with the tour, in the same transaction.
3. Send calendar writes from an outbox table, with the tour id as the calendar's key, so a late success is not added twice.
4. Ship the log lines and timings to the team's monitoring, and page on the age of the oldest waiting tour.
