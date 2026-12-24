# Claims

- "Removing names is not treated as enough, so the text is not sent." | src/usedesk/api.py try_prompt | tests/test_desk.py test_restricted_place_stops_and_nothing_is_sent
- "A pilot week is refused while a check is open or marked high." | src/usedesk/api.py log_week | tests/test_desk.py test_pilot_needs_all_checks_and_none_high
- "No model writes a figure or a next step." | src/usedesk/api.py report | tests/test_desk.py test_report_totals_and_next_steps
- "A small fallback model may write it, and the line under the draft says which one did." | src/usedesk/api.py try_prompt | browser walk
