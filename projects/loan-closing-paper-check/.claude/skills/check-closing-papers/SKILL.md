---
name: check-closing-papers
description: Check a folder of text loan papers against each other and the term sheet, and draft one request to the borrower.
---

From the project folder, with FOLDER holding term-sheet.txt and the papers:
`PYTHONPATH=src python3 -m closingcheck check FOLDER`
Add `--today YYYY-MM-DD` to fix the day. File names as in src/closingcheck/data/papers.
Show the request as printed. Report every "For a person" line; do not fill it in yourself.
