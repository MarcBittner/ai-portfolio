# What stands behind the README's figures and absolute sentences

- "Say yes to everything for free, and the board pack is 5 working days late with a margin of 26.7%." | tests/test_main.py:25 | first screen, margin worked out by hand: (1,180,000 - 648,000 - people - overage) / 1,180,000
- "The paid change moves behind the board pack, and the client is asked for $47,300 of the $50,000 it can sign for." | tests/test_package.py:79, tests/test_main.py:40 | pytest: 6 x 1,400 + 22 x 1,400 + 6 x 1,350
- "After a second week no mix of answers keeps every limit." | tests/test_package.py:130 | pytest and a browser walk
- "All packages are compared." | tests/test_package.py:113 | pytest: 4 x 5 x 2 x 3 = 120 outcomes, the suggestion checked against each
- "The limit: a plan is the best of up to 121 orders of the work, so a better order can exist." | src/steeringpack/schedule.py:162 | with 240 instead of 120 further orders the sample's dates and costs stay the same
- "If other work fills the gap, the claim is worth nothing." | tests/test_package.py:61 | pytest
- "It is rounded down." | tests/test_main.py:53 | pytest
- "The board pack slips by 1 working day, and the claim is worth only $4,200, because the team fills most of the wait with other work." | tests/test_package.py:224 | pytest: three data engineers stay one day longer than without the event, 3 x 1,400
- "In the sample that waiver earns $320 more, and the app still suggests the correction." | tests/test_package.py:188 | pytest: 408,580 - 408,260
