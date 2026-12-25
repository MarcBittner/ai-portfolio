# Claims checked

- "The rewrite parses each page once." | src/bench/parsers.py:23 | read both parsers; live benchmark showed 40/40 for both
- "Speed counts only next to correctness." | src/bench/bench.py:45 | live benchmark printed "output identical: true"
- "Speed is turned into money." | src/bench/bench.py:39 | live table showed pages per second and dollars per million; two runs of the local copy gave different speeds
- "Browser rendering sits in one function." | src/bench/render.py:10 | live page showed "Rendering mode: snapshot"; the Selenium path was not run
- "it gives the speed ratio, the cost change and whether the output is identical." | src/bench/static/index.html:28 | live run

## Not run

- Selenium rendering, the Docker build and the Procfile.

## Pictures

- pending: added later by a script.

## Unsure

- none
