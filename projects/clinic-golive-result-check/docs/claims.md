# Claims and where they are backed

- "see which results would be stuck, missed or shown twice" | src/golivecheck/engine.py | tests/test_core.py, as installed
- "changes the site setup until none are" | src/golivecheck/engine.py | tests/test_core.py, every change together, and each one is needed
- "Nothing you type is stored." | src/golivecheck/api.py | the database is in memory and closed per request
