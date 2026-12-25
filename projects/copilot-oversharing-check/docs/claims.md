# Claims checked

- "It checks permissions, not prompts." | src/oversharing/engine.py:95 | asked five built-in questions as four people; a file showed only where `why` found a group, guest or all-staff entry
- "Whether a person gets a file depends on the file's access list and the person's groups." | src/oversharing/engine.py:119 | same run; the guest never got an all-staff file
- "A card or insurance number needs a valid check digit." | src/oversharing/engine.py:24 | detect() on "4111 1111 1111 1112" gave nothing; on "4111111111111111" gave a card; on dotted and double-spaced forms gave nothing; on "order 100000009" gave an insurance number
- "It writes a script and does not run it." | src/oversharing/engine.py:147 | pressed Generate PowerShell on the live page; read engine imports (copy, re) and the three server dependencies, none of which connects out
- "Your fixes live in the open page." | src/oversharing/web/index.html:76 | applied fixes on the live page and reloaded; status returned to 0 fixed
- "A Python module with 11 files, four people and five sites" | src/oversharing/tenant.py:28 | counted DOCS, PEOPLE and SITES in Python: 11, 4, 5
- "Lists up to five matching files, why the person can open each, and whether they should see it" | src/oversharing/engine.py:127 | read the slice; the question about the warehouse plan returned at most five
- "Two files are marked "Should not see this", including the salary bands spreadsheet." | src/oversharing/tenant.py:29 | Try it step 1 on the live page

## Not run

- `docker build` is not printed; the Dockerfile was not built (no Docker here).

## Pictures

- pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- none
