# What was run for each claim

- "Raw messages are never edited." | src/leakreplay/schema.sql:3 | searched `src` for UPDATE, DELETE and DROP statements: none; `raw_reading` is written once by the INSERT in `rebuild` and only read by views
- "A pulse factor is never guessed." | src/leakreplay/schema.sql:39 | `test_unregistered_serial_is_held_not_guessed` and `test_own_readings_hold_every_serial_until_registered`; removed a registered serial in the browser and the meter went back to blind
- "It becomes "2 water, 4 bad data, 1 meter blind."" | tests/test_api.py:27 | `test_the_feed_as_read_today_raises_six_alarms_five_of_them_not_leaks` and the browser walk at 1360 and 390 px
- "The advice is 45 minutes: both leaks are still caught, with less water lost than at 60." | tests/test_api.py:75 | by hand: 45 x (18 + 90) = 4,860 litres and 60 x (18 + 90) = 6,480 litres; `test_sweep_matches_the_hand_count`
- "In the sample, reusing the old factor would read the new meter ten times too low." | src/leakreplay/sample.py:20 | EL-0473 is 1 litre per pulse, EL-9120 is 10
