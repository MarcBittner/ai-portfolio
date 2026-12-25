# Claims

- "In a few seconds the release gate marks five sources publish and three hold: a hostname that does not resolve, an expired login, and a redesigned page with two fields missing." | src/crawl/quality.py:19 | live page and local crawl: 5 publish, hold moved-dns, members-only, redesigned-profiles (city, employees 38%)
- "A table headed "Side by side" compares the runs: the unpaced one gets banned by one site and collects fewer pages." | src/crawl/static/index.html:111 | live page: banned 0 and 1, collected 56 and 41
- "Six checks run both crawlers again." | src/crawl/evaluate.py:27 | live page: 6 of 6 pass
- "The peak writer queue reads 2 or less." | src/crawl/crawler.py:21 | live page with limit 2: 2 of 2
- "A model is asked only why a fetch failed." | src/crawl/diagnose.py:64 | searched src for gateway_chat: one caller
- "**The quoted line must show the cause.**" | src/crawl/diagnose.py:55 | check() with a quote absent from the trace and a quote lacking the marker: both rejected
- "The model picks one of five causes and copies a trace line." | src/crawl/diagnose.py:10 | CAUSES has 5 entries
- "The limit: a very short quote can match, because code then keeps the whole line." | src/crawl/diagnose.py:50 | check() with evidence "d" accepted
- "The limit: some oddly shaped replies, such as a list as the cause, fail the request instead." | src/crawl/diagnose.py:48 | check() with cause ["dns"] raised TypeError
- "Crawling and release decisions use no model:" | src/crawl/crawler.py:15 | read crawler.py and quality.py
- "**One request in flight per host.**" | src/crawl/crawler.py:53 | read fetch_one(): lock held around both fetches when polite
- "**A bounded queue to the writer.**" | src/crawl/crawler.py:21 | peak 2 of 2 and 3 of 5; unpaced peak 36
- "**200 OK is not success.**" | src/crawl/quality.py:28 | redesigned-profiles returns 200 and is held
- "A source is held below 90% of its pages or below 95% filled in any field." | src/crawl/quality.py:9 | read report(): MIN_COVERAGE 0.9, MIN_FILL 0.95
- "In the paced run a login redirect or a block opens that site's stop switch at once, and three name failures do the same." | src/crawl/crawler.py:84 | local and live crawl: one 302, three dns, circuit open
- "a 429 or 503 is tried up to four times, with a random backoff in the paced run." | src/crawl/crawler.py:87 | read fetch_one(): MAX_TRIES 4, sleep only when polite

## Not run

- A browser run against a local server; the steps were done on the live address and the run block in a copy.

## Pictures

- docs/main.webp and docs/after.webp: pending, added later by script.

## Unsure

- Page counts depend on timing in the simulation and could differ on a very slow machine.
