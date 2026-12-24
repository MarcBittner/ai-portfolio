# Design review: contain failures between the parts of one service

Status: proposal, shown working in the lab of this project. All numbers come from that lab, which is four processes on one machine.

## What is needed

One FastAPI service runs sign-in, search, booking, notes, claims and payouts. Every process serves every path. So whatever one part uses up is gone for all of them:

| What runs out | How | Who goes down |
|---|---|---|
| The event loop | a synchronous call inside `async def` | everyone in that process |
| The thread pool | plain `def` routes that wait for a slow answer | every other plain `def` route |
| The database pool | a session held open during an outside call | everyone who queries |
| A table | a migration that waits for its lock behind a long query | everyone who touches the table, in every process |

The change must do three things. A fault in one area must stay in that area. It must be possible to undo it in minutes. It must not need more processes or database connections than today.

## Three options

**A. Keep one service and fix the calls.** The scan lists the lines. Each fix is small and good. But it covers only the calls we know about, and new code arrives every week.

**B. Slices of the same image.** The same code and the same release run as several services. The load balancer sends each one only some of the paths. Every slice can still serve every path, so the way back is a routing change. The database stays shared.

**C. Separate services.** Own code, own data, own release. This is the strongest wall, and the only one that also splits the database. It needs contracts between teams and a move of data, and it cannot be undone quickly.

## The choice

B, together with the scan from A as a check on every pull request. The scan stops the faults it can see before they are merged. The slices limit the harm of the ones it cannot see. C stays open: after some months the slices show which area is worth a service of its own.

For the sample the best plan has four slices: Claims, Notes and Payouts alone, and Sign-in, Find a therapist and Booking together. All 203 groupings were compared. When the whole grid is measured first, the second plan comes close (60 to 80 requests in four runs). It can then win, and one version of it puts Sign-in beside Notes. The cost is real: Payouts had 20 connections to borrow and now has 5, so a rush on payday makes its slowest requests slower. The page measures it.

## The order, and how each step is undone

1. **The scan with a baseline.** Old findings are accepted, new ones fail the build. *Undo:* remove the build step.
2. **A time limit for migrations.** `lock_timeout` and a retry in the migration runner. It comes early because no slice helps here. *Undo:* remove the setting.
3. **Cut out Claims,** the area that hurts the others most on the grid. Start its processes, wait until they are healthy, add one listener rule, and take the same number of processes from the old service. Watch it for a week. *Undo:* delete the rule. The old service still serves the path, but give it back its processes first.
4. **Payouts, then Notes,** the same way, one at a time.
5. **Release slices one after another,** the least important first. Until this is done, a bad release still reaches all slices together. *Undo:* go back to one release step.

A release runs the old and the new copy of a slice side by side. The database must have room for that: steady use plus the largest slice. The plan search refuses plans where it does not fit.

## Who owns what

| Owner | Owns |
|---|---|
| Infrastructure team | the image, the routing rules, the connection budget, the migration runner, the scan and its rules |
| The team of an area | its slice: findings, alerts, how many processes it asks for |
| Both | the baseline file. An entry leaves it when the line is fixed. A new entry needs both to agree |

## What to watch

For each slice: the share of requests answered within one second, the time since the event loop last ran, threads in use, database connections in use, and requests that wait. The lab serves these at `/metrics`. For the database: total connections against the limit, and how long the oldest lock request has waited. The first limit that fills up names the kind of fault.

## What would change the decision

- The database is the usual cause of trouble. Then slices help little, and a read copy or option C for one area comes first.
- One area needs most of the processes. Then the others are left with too few to lend, and the count must grow before the cut.
- The share of calls the scan can follow falls well below what it is for the sample. Then its silence means little.
- The slices drift apart because someone gives one of them its own release. That is option C without the contracts, and should be decided, not slid into.
