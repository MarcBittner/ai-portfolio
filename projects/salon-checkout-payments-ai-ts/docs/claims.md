# Claims in the README and what was run

The live address was out of reach of the network used here, so "local" means the app built from this folder and driven in Chromium. The model was a stand-in server that returned replies chosen to pass or to break the checks.

- "Digits in a reply must match the computed facts. Code picks the shade, slot or staffing first, and the model only words it. A reply that said to staff 9 colorists was replaced with the rule-based answer. The limit: a digit only has to occur somewhere in the facts, so a right number can stand in a wrong place. Numbers written as words, such as nine or half price, get through." | src/ai.ts:64 | stand-in reply with 9 colorists: rejected, ungrounded number 9, rules answered. Broken on purpose: nine and half price passed, the stated limit
- "A color reply must name the shade that code picked. Without it, the reply is replaced. The limit: an invented second shade can slip in beside the right one. In a test, Midnight Haze did." | src/ai.ts:123 | stand-in reply without the shade: rejected, does not name it. Broken on purpose: the right shade plus Midnight Haze passed, the stated limit
- "Known override phrases stop before the model. Card numbers, email addresses and phone numbers in common formats are removed from the question first. The limit: both are pattern lists. New wording passes, and so does a phone number with brackets around the area code." | src/ai.ts:96 | local: the sample override gave 0 tokens and no request at the stand-in. A question with a card number reached it as [card]
- "A budget of 2,400 tokens caps model use. When the next call would go over, rules answer instead. The limit: tokens are estimated from the text length, and calls that fail are not counted." | src/ai.ts:107 | stand-in: asked different questions until 2,389 tokens were spent, the next was answered by rules (budget reached). Read: a failed call returns before spent is raised
- "The AI has no access to payments. Its code holds no link to the register, so it can only return text. The limit: staff can still act on a poor answer." | src/ai.ts:75 | read: Governor holds a budget, counters, a cache and the model call, and ai.ts imports only node:crypto
- "The payment shows as unknown: $115.00 with a $15.00 tip." | src/payments.ts:47 | local: read on the page. 7500 + 2500 + 1500 cents
- "The key is the same, so there is still one payment and one capture." | src/payments.ts:43 | local: second Charge, one row, processor captures 1
- "The register and the processor both show $100.00." | src/payments.ts:122 | local: read in the books line after the refund
- "It replays eight fixed model replies, good and bad, through the same checks." | src/ai.ts:138 | local: 8/8 pass
- "Network down: a charge of up to $150 is queued on the device and sent by Restore network." | src/payments.ts:15 | OFFLINE_LIMIT_CENTS is 15000. Local: T-1001 queued, then sent by Restore network
- "A larger one is refused and nothing is charged." | src/payments.ts:63 | local: T-1002 at $174 plus tip refused with no payment row, T-1001 queued, then sent by Restore network
- "Refunds: each has its own key and cannot exceed what is left on the payment." | src/payments.ts:96 | npm test: refunds are idempotent, capped at what is left
- "`node:test`, 14 tests, plus the eval on the page" | test/payments.test.ts:5 | npm test: tests 14, pass 14

## Not run

- The live address, and so a real model. The steps were walked locally with a stand-in model and once with none.
- The Dockerfile: no Docker daemon here.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

- No sentence is left open.
