# What backs the README

For the reviewer. Each line: the sentence, where the code does it, what was run on a local copy and what came out.

- "The model only picks from a short list." | projects/wholesale-storefront-order-guides/src/storefront/assist.py:32 | Stand-in replies "7", "0" and "the best one": no product chosen, "pick one yourself" shown. Reply "2": the second option taken, right or not, so the README names that limit.
- "Clear matches do not use the model." | projects/wholesale-storefront-order-guides/src/storefront/assist.py:48 | The log of the stand-in gateway shows prompts for "mozz" and "tomatos", none for "parm" or "gloves". "chese" ranks mozzarella and parmesan the same.
- "A suggestion is not in the cart until you press Add to cart." | projects/wholesale-storefront-order-guides/src/storefront/static/index.html:82 | Pressed Read it: the cart did not change. Sent a price of 1 cent to /api/price: ignored, 7140 used.
- "The same order key gives one order." | projects/wholesale-storefront-order-guides/src/storefront/pay.py:23 | Same key sent again, also with a bigger cart: first order returned. 40 calls with one key, 20 at a time: one order number. By reading: the payment check at line 28 runs before the key is stored at line 36, so the README names that. Break attempt: promo code after checkout returned the old total, so the README lists this fault.
- "The app works without a model." | projects/wholesale-storefront-order-guides/src/storefront/assist.py:29 | Pressed Read it with no gateway: "pick one yourself" with a button per product.
- "The total is $656.30." | projects/wholesale-storefront-order-guides/src/storefront/cart.py:26 | Pressed Fill to par as Corner Pizzeria: $656.30 for 3, 3, 2, 3 and 1 cases.
- "Two words are clear and are matched by rules." | projects/wholesale-storefront-order-guides/src/storefront/assist.py:48 | parm and gloves: "rules: one clear best match". mozz and tomatos: choice needed.
- "Searches 30 products and copes with kitchen slang and common typing errors" | projects/wholesale-storefront-order-guides/src/storefront/search.py:6 | Searched evoo, taters, chix wings, mozzerella: the right goods came first. The catalog has 30 entries.
- "Amounts are kept in whole cents." | projects/wholesale-storefront-order-guides/src/storefront/cart.py:36 | Discounts use whole-number division.
- "Orders under $150 pay a $15 fee." | projects/wholesale-storefront-order-guides/src/storefront/cart.py:5 | 15000 and 1500 cents in the code. Two cases of mozzarella ($142.80): fee added. Four cases ($285.60): no fee.

## Not run

- The live address: this session's network refuses the host. All five steps were done on a local copy in a real browser.
- A real model: none is reachable from here. A local stand-in gateway gave good and bad replies.

## Pictures

- docs/main.webp and docs/after.webp: pending, taken later by the script.

## Unsure

- Nothing left in the README.
