# Claims and how they were checked

- "Re-identifying a field checks role and purpose." | src/field_vault/policy.py:26 | analyst re-identify denied; care_coordinator with treatment got Ada Quill; role is taken from the request body
- "Names and member ids are stored as keyed codes." | src/field_vault/deid.py:23 | analyst read of member_name returned tok_...; read the default key in the source
- "Code does the replacing, from the spans the detector returns." | src/field_vault/notes.py:94 | stub model replies "sorry" and an empty span list left the note unchanged
- "The offline detector is narrow." | src/field_vault/notes.py:50 | a new name, 03/14/1972, (415) 555-1071, a ZIP and an identifier on the first of two lines all passed
- "The audit log is hash-chained." | src/field_vault/audit.py:39 | Tamper #0 reported entry 0; popping the last entry still verified; reset emptied the log
- "All 20 rows are unique on birth year, short postcode and visit month, although names are hidden." | src/field_vault/privacy.py:26 | GET /privacy gave k_min 1; the panel read 20/20
- "Grouping by birth decade gives groups of at least 3." | src/field_vault/privacy.py:49 | GET /privacy/sweep gave k_min 3 for birth-decade + zip3
- "It looks for common email forms, phone numbers like 415-555-1071, social security numbers like 123-45-6789, dates like 1972-03-14 and names on the sample list." | src/field_vault/notes.py:38 | detect() in offline mode replaced 123-45-6789 and left 123 45 6789

## Not run

- The live address is blocked by this session's network. All Try it steps were done in Chromium on a local run with LLM_MODE=offline and no model keys.
- No real model provider or Ollama was called.
- Tests ran on Python 3.13, not 3.11. 13 live smoke tests were skipped.

## Pictures

Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing kept.
