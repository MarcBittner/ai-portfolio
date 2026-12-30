# What backs the README

- "A note becomes draft lines." | src/tcard/core.py parse | test_note_becomes_lines
- "A part the rules cannot read is listed with the reason." | core.py parse | test_what_is_not_understood_is_listed
- "Cards wait in the browser while the signal switch is off." | static/index.html send | browser check with the switch off
- "A card sent again is not added twice." | core.py sync | test_lost_reply_saves_once
- "A changed office figure is a conflict." | core.py sync | test_office_change_is_a_conflict_not_an_overwrite
- "A day cannot go above 16 hours." | core.py sync | test_day_limit
