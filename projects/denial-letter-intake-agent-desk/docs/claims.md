# Claims checked for the README

- "A page that cannot be read is marked for a person." | src/dlintake/agent.py:53 | D-06 made no calls
- "An approval needs the right role and a name." | src/dlintake/api.py:88 | wrong role refused with 422; a second identical approval returned 200
- "Some identifiers are masked." | src/dlintake/agent.py:12 | the API responses held no P-1003, 555-0103 or M. Okafor; they held 221 Cedar, Osei and CLM-48211
- "**Checklist:** five items are blocking. The app's text calls them the first five, but the fifth blocking item is seventh in the list." | src/dlintake/engagement.py:22 | ticking the first five boxes in Chromium left the verdict at not ready
- "**Engagement plan:** six phases with their deliverables." | src/dlintake/engagement.py:3 | counted the list
- "All letters, patients and systems are invented." | src/dlintake/systems.py:1 | read systems.py and ingest.py

## Not run

The Try it steps could not be run on the live address: it answered 404. They were run in Chromium against a local server.

## Pictures

Pending.

## Unsure

Whether the live address will answer later.
