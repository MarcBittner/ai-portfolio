# The model

This page says what the search counts, what it leaves out, and six tiny systems worked out by hand.
The tests in `crates/core/tests/tiny.rs` read these six files and expect these numbers.

## What a loss is

One token stands for one bond worth 1.00. All amounts are invented. The loss is what the thief walks
away with: tokens in an account the thief controls, plus money paid out to the thief, minus money the
thief paid in.

A token is *loose* when the thief holds it and no bond stands behind it. The rule "no token without a
bond" is broken when a loose token can exist, or when an admin change comes through (then the loss is
"no limit").

The mint key alone can create tokens without a bond in the account of a customer who is already
approved. The next comparison finds them. The model counts no loss for this, because the thief holds
nothing: it assumes that approved customers are known and that the company destroys those tokens. **If
a customer may work with the thief, this assumption is wrong for you:** give the mint key the power
`approve` too, and read the result.

## State

`hour`, `approved` (the thief's account is on the list), `paused` (no, by the watcher, by a person),
`queued` (hours since an admin change was queued), `price`, `age` of a false price, `pending` price and
hours until it counts, hours until the next price may be sent, for each cap the hours
until it is free again, `loose` (a loose token exists). The roles of the thief are fixed for one
search. For each state the search keeps the highest loss, then the fewest moves, then the earliest hours.

## Moves

At each full hour the thief may do any number of these, if a stolen key allows it:

| Move | Needs | Effect |
|---|---|---|
| approve own account | `approve` | tokens can be created there |
| create tokens | `mint`, approved, not paused, cap | loss grows by the amount, tokens are loose |
| pay out to self | `redeem`, not paused, cap | loss grows by the amount; tokens and bonds fall together, so no alarm |
| swap | `swap`, not paused, cap, price not too old | loss is the amount minus the quoted price; the tokens have bonds |
| buy in the window | no key, not paused, cap, price not too old | loss is the amount minus the price; the part not paid for is loose |
| publish a price | `price`, one step, not too often | counts after its waiting time |
| emergency price | all emergency signatures | counts at once |
| start again | `start`, or `compare` (a false "all matches") | ends a pause |
| queue, then use an admin change | `admin` | no limit, if nobody cancels it first |
| wait | nothing | one hour passes |

Two moves are left out because they can never help: pausing, and creating tokens for a customer. The
plain search described below includes them.

Between two hours the company acts: the comparison runs at every multiple of its interval and pauses if
a token is loose or if the price in force or the pending price is not the true one. The true price is
always 1.00 here. The company's own price service keeps a true price fresh and does not fight a false
one. A person cancels an announced admin change after the time the file gives. **Nobody takes a key
away from the thief**, so the loss is what the limits and alarms alone allow.

## Why these shortcuts lose nothing

Each of them only leaves out attacks that cannot be better than one that is kept.

1. **Full caps.** Fix one attack and look only at its amounts. Which moves are allowed at which hour
   does not depend on them, because one loose token rings the alarm as loudly as a million. The gain is a
   sum of amount times a fixed number, and each cap says: the amounts of any N hours in a row add up to at
   most the cap. Such a system of "consecutive" limits has its best point where every amount is either
   nothing or the full cap (its matrix has the consecutive-ones property, so all corners are whole
   multiples of the cap). So using less than the full cap never pays. This needs a cap that slides: "the
   last 24 hours". With a cap period that starts at the first use it is false: a thief opens the period
   early with one token and has the cap back sooner. Buying is rounded up to whole tokens, which can only
   add less than one token for each use, and nothing at all when the cap is a multiple of 10,000.
   For the price: a lower price raises every gain, and any false price rings the same alarm. So the lowest
   allowed price is tried, and next to it only the prices that lead back to the true one: a thief who sets
   a false price, swaps and puts the true price back before the comparison rings no alarm at all. (The
   first version of this search missed both points. The plain search below found them.)
2. **Full hours.** The ledger counts periods, ages and waiting times in full hours. Moving every action
   back to the start of its hour keeps all these differences allowed, and can only skip comparisons.
3. **Take now.** Paying out rings no alarm, always gains the same, and takes nothing from another move.
   So when it is possible it is done at once. The same holds for a swap when the price cannot
   fall further for this thief, and for the window if the alarm will ring anyway.
4. **Cut off.** Before the search some simple attacks are tried. A state is dropped when even using every
   cap at the best price until the end would not reach the best of those, or would only reach it with
   more moves.
5. **A price that is seen before it counts.** If a new price waits an hour or more and the comparison runs
   at least every hour, the comparison pauses before the price counts. Without a key that ends a pause,
   and without the emergency price, the price key then brings nothing and is left out.

`crates/core/tests/plain.rs` compares all this with a plain search that has none of the shortcuts and
tries every smaller amount and every price step on tiny systems. The random attacks in
`crates/lab/tests` use any quarter of an hour and any amount.

A description that would need more than 1,200,000 states is refused with a message. It is never
searched in part.

## What the thief cannot do in this model

- Stop the watcher or the custodian. With the watcher's key the thief can say "all matches", but the real
  watcher goes on and pauses again at its next comparison.
- Sign a false statement as the custodian. The custodian's key is not in the description.
- Change the time.

When the watcher made a pause because of the price alone, it ends that pause itself once the price is true
again and tokens and bonds match.

The payouts are limited only by the cap. If the caps of 72 hours add up to more than all tokens in
circulation, the real loss is smaller than the number here.

## Six systems by hand

Fee-free, caps as given, comparison on the full hour, first move at hour 0. "0:00" is the hour.

### 1. A cap that comes back

`1-cap.toml`: 6 hours, pay out 10 every 2 hours. Payouts at 0, 2 and 4: **payout 30**. Tokens and bonds
fall together, so nothing stops it.

### 2. Two keys, and an alarm that works

`2-pair.toml`: create 10 an hour, comparison every hour. Alone, `maker` has no approved account and
`approver` creates nothing: **0 and 0**. Together: approve, create 10 at 0:00. The comparison at 1:00
pauses. **Pair 10**, two moves.

### 3. The key that stops also starts

`3-restart.toml`: the same with a key that may stop and start. maker + approver **10**, each pair with
the stopper **0**, all three: 10 at each of the hours 0 to 5, with a start before each of the last five:
**60**, 1 + 6 + 5 = 12 moves.

### 4. A price in steps

`4-price-steps.toml`: 4 hours, one step of 10 % an hour, counted one hour later, window 100 once. The
comparison sees a pending price. `publisher` alone: published at 0:00, paused at 1:00 before anybody can
buy at 0.90: **0**. `stopper` alone **0**. Together: publish at 0, 1 and 2; in force at 1:00 0.90, at
2:00 0.81, at 3:00 0.729. Start and buy 100 at 3:00 for 72.9, rounded up to 73: **27**, five moves.
Buying earlier gives 10 or 19.

### 5. An admin change nobody cancels in time

`5-admin.toml`: a change waits 2 hours, people cancel within 3. `boss` alone queues at 0:00 and uses it at
2:00: **no limit**, two moves. `payout` alone: one payout, **5**. With a waiting time of 4 hours the
change is cancelled first: `boss` **0**, both together **5**.

### 6. An emergency price that grows old

`6-emergency.toml`: 5 hours, lowest price 0.10, too old after 2 hours, window 100 every 2 hours, one swap of
50 at most 20 % under the price, comparison every 2 hours.

- `emergency` alone: price 0.10, buy 100 for 10: **90**. Paused at 2:00.
- `stopper` alone **0**. `quoter` alone: 50 at 0.80, pays 40: **10**.
- emergency + stopper: 90 at 0:00. At 2:00 start, the price is 2 hours old and still counts, 90. At 4:00 it
  is too old, so a new one is sent: 90. **270**, moves: price, buy, start, buy, price, start, buy = 7.
- emergency + quoter: 90, and 50 at 0.08 for 4, so 46: **136**.
- stopper + quoter **10**.
