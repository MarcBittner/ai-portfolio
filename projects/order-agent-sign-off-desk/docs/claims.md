# Claims and where they are backed

- "With the careful line the agent books 90 of 240 orders alone, none wrong." | tests/test_api.py:35 | opened the page: 90 of 240, 0 wrong, first year -$2,393
- "Now it books 139 alone, still none wrong." | tests/test_api.py:42 | pressed the button: 139 of 240, 0 wrong, $33,979
- "The advice is a person confirming the next 101 bookings first." | tests/test_api.py:56 | pressed through to November: 48 clean, 149 needed
- "48 clean bookings show only that fewer than 6.1 in 100 are wrong." | src/signoff/line.py:97 | by hand: 1 - 0.05^(1/48) = 0.0605
- "Accepting 2 in 100 takes 149 clean ones, so a person confirms until then." | tests/test_line.py:97 | by hand: ln 0.05 / ln 0.98 = 148.3
- "No mistakes is not the same as safe." | src/signoff/line.py:97 | tests/test_line.py checks the limit against known values
- "The value limit is one of the two, so the largest is now worth $93,765." | tests/test_api.py:43 | highest value among the 139 in records.json, found by a separate script
