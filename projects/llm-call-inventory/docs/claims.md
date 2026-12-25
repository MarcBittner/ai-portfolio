# Claims

- "The code is parsed, not run." | src/call_inventory/scanner.py:116 | pasted code on the live page was listed; scan_source uses ast.parse
- "One rule function serves both checks." | src/call_inventory/catalog.py:36 | read assess() in app.py and call() in gateway.py; both use catalog.check
- "A model the scan cannot read is refused." | src/call_inventory/catalog.py:41 | live page, Scan pasted code: model unknown, "cannot be approved"
- "Log records are chained." | src/call_inventory/gateway.py:52 | pytest log test; verify() of a log with the last record removed returned True
- "You see 5 model calls found, 4 need work." | src/call_inventory/app.py:53 | live page
- "It is allowed, with 3 identifiers removed, and shows the text that would be sent." | src/call_inventory/gateway.py:20 | live page

## Not run
None of the Try it steps. They were pressed on the live address with headless Chromium.

## Pictures
pending

## Unsure
None.
