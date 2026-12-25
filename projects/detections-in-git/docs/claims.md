# Claims checked for the README

- "The top line shows \"5 of 7\" techniques proven and 5 false alerts." | src/detgit/engine.py:126 | live page and replay of the starting rules
- "False alerts drop to 0." | src/detgit/engine.py:34 | live page and ci: false alerts 5 to 0
- "Marks seven techniques as proven, missed or without a rule" | src/detgit/engine.py:137 | read the code
- "**A model drafts, code decides.**" | src/detgit/draft.py:73 | tests/test_core.py: a draft using an unknown field is rejected and the template used; live page: model draft rejected
- "**Coverage is proven by replay.**" | src/detgit/engine.py:135 | live page: merged rule turned the square green
- "**A change is blocked if it loses a replayed attack.**" | src/detgit/engine.py:153 | servers-only change: blocked, lost T1059.001
- "**A merge asks for approval.**" | src/detgit/api.py:101 | tests/test_core.py: merge and playbook step without approval return 409
- "**Data:** 84 invented raw records from endpoint, network, cloud audit and sign-in feeds." | src/detgit/telemetry.py:30 | pipeline view: 84 raw, 83 normalised
- "**Starting point:** five rules, two techniques without one, and five false alerts." | src/detgit/engine.py:14 | tests/test_core.py
- "The server keeps up to 500." | src/detgit/api.py:44 | read the code

## Not run
- A model call against a local gateway: none here. A model draft was seen on the live address.

## Pictures
- pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
- none
