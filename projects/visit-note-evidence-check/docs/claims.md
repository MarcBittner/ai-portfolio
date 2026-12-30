# Claims

- "Checks every line against the visit transcript" | src/notecheck/check.py check_line | tests/test_core.py planted faults
- "Lists what the note leaves out" | src/notecheck/check.py left_out | tests/test_core.py
- "The server checks again and refuses while anything is open" | src/notecheck/api.py sign | tests/test_api.py
- "Codes held until the line is resolved" | src/notecheck/check.py codes | tests/test_core.py
- "Nothing is stored" | src/notecheck/api.py | drafts are held in memory only, at most 50
