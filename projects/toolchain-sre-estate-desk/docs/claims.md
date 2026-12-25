# Claims

Local runs: `pip install -e '.[dev]'`, `pytest`. Live: headless Chromium, 2026-12-24.

- "The alert uses two windows." | src/estatedesk/data.py:54 | read slos(); live registry alert read page at 14.8x and 9.2x
- "It pages when the one-hour burn is at least 14.4 times and the six-hour burn at least 6." | src/estatedesk/data.py:54 | read slos()
- "It opens a ticket when both are at least 1 and it does not page." | src/estatedesk/data.py:55 | live portal row read ticket at 1.6x and 1.4x
- "The burn figures are fixed sample values, not measured." | src/estatedesk/data.py:51 | read slos()
- "The budget sets the change policy." | src/estatedesk/data.py:66 | live policy column
- "Below zero it says to freeze risky changes." | src/estatedesk/data.py:66 | live registry row at -20.4%
- "Under 25 percent it says to slow rollouts." | src/estatedesk/data.py:66 | live portal row at 12%
- "This is advice on the page, and nothing enforces it." | src/estatedesk/api.py:54 | read the routes: no write routes
- "The postmortem comes from a template." | src/estatedesk/api.py:54 | pressed Draft blameless postmortem live
- "No model writes it, and only the two recorded incidents can be drafted." | src/estatedesk/api.py:39 | read; unknown id answers 404 in pytest
- "Waves state their start condition." | src/estatedesk/data.py:152 | live roadmap table
- "The app prints the condition and does not test it." | src/estatedesk/data.py:152 | read roadmap(): gate is a string
- "48 teams across 8 business units, built from a fixed seed, so each start gives the same figures." | src/estatedesk/data.py:15 | live page showed 48 teams

## Not run

- Run with `--port 8080`: run on port 8127 instead.

## Pictures

Pending.

## Unsure

None.
