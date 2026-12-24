# Where the README's claims are backed

- "Up to three edits that get the reader further, tested before they are offered" | src/guiderun/walk.py:261 | each edit the app offers on both samples, 13 in all, was followed again: the reader gets further and the author still gets to the end
- "`lab/record.py` runs 23 lists of commands in Linux network namespaces (kernel 6.18, December 2026)." | tests/kernel_record.json:3 | `python3 lab/record.py` a second time on a scratch copy: the same 23 cases and 108 commands, same results
- "The author gets through 6 steps." | tests/test_sample.py:12 | `pytest tests/test_sample.py`
- "and **What changed in the guide** lists the 5 changes as a diff." | tests/test_sample.py:31 | the guided path pressed through in a browser at 1360 and 390 px
- "**Limits:** 60,000 characters and 200 commands per guide." | src/guiderun/main.py:42 | 60,001 characters refused in `tests/test_api.py`; the 200 is MAX_COMMANDS in walk.py
