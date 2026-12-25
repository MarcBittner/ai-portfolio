# Claims

- "The forecast is plain code." | src/playbook/forecast.py:1 | read forecast.py and plan.py: neither imports the model client; eval ran offline
- "A brief naming another location is rejected." | src/playbook/brief.py:57 | brief.check rejected "Galleria expects more."
- "The limit: another short form of a name passes, and so does a reply marked offline." | src/playbook/brief.py:57 | brief.check passed "The Tap House is busy."
- "The second pass reads the evidence." | src/playbook/invoices.py:1 | live walk: two lines dropped with their reasons

## Not run

- `./run.sh setup`: this machine's python3 cannot make a venv, so the same venv and install were made with uv. `test` (24 passed) and `eval` were run through run.sh; `serve` was not, the live address was walked instead.

## Pictures

Pending: main.webp and after.webp are added by a later script.

## Unsure

Nothing.
