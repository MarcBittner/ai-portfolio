# Claims

- "Each server is compared with itself." | src/hfw/detect.py:46 | minute by minute run: web-07 drift from 35, cache-01 from 44
- "A single spike does not alert on a limit." | src/hfw/detect.py:37 | live: web-03 spike raised no alert
- "Causes come from fixed rules." | src/hfw/investigate.py:13 | live clicks on web-07, db-02, cache-01
- "The server web-07 shows warnings before a limit is crossed, and cache-01 and db-02 show warnings too." | src/hfw/fleet.py:61 | live minute 45
- "Shows eight web, two database and two cache servers with their status" | src/hfw/fleet.py:9 | ROLES; live table

## Not run
- Nothing: the Run it block was run in a clean copy on Python 3.11 with the port changed; the page answered 200.

## Pictures
pending

## Unsure
none
