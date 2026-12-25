# Claims

Checked with Node 22: `npm test` (14 of 14 pass) and a Chromium walk of the live address.

- "Three faults come out of the call simulation." | src/platform.ts:52 | live: the same ticket passed at 300 ms and failed at 1200 ms
- "The handset's REGISTER and outbound INVITE are resent on the RFC 3261 timer T1 and sign-in uses digest authentication, over a virtual clock with a set round trip." | src/sip.ts:50 | read the code; call ladder showed the repeated INVITE
- "The cause is read from the logs." | src/incidents.ts:99 | live finding quoted the log lines
- "The diagnosis function takes the log lines and not the ticket number." | src/incidents.ts:99 | read the signature
- "It knows these four patterns and no others." | src/incidents.ts:99 | read the function
- "A replay gives the same result each time." | src/sim.ts:2 | tests; the clock is virtual with no random source
- "The fix is checked at six round trips." | src/incidents.ts:139 | live Check all link speeds showed six rows
- "The sweep runs 80, 300, 600, 900, 1200 and 1800 ms." | src/incidents.ts:139 | same

## Not run

- `docker build`: not run, images are not built here.

## Pictures

- The two pictures already in docs/ were kept.

## Unsure

- none
