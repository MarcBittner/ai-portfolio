# Claims checked for the README

- "The shell, package manager and permission checks read the built image." | src/releasegate/checks.py:46 | pytest; live fluent-bit fails no-shell, no-setuid on files from bash and passwd
- "Promotion does not rebuild." | src/releasegate/pipeline.py:66 | live: nginx candidate 1559a578ccbc became stable 1559a578ccbc
- "A vulnerability blocks only when it is critical or high and has a fix." | src/releasegate/checks.py:42 | live DEMO-2026-0127 (low, no fix) reads tracked; pytest
- "The web app checks a signature before promotion." | src/releasegate/pipeline.py:75 | read the code; live promote succeeded with a signature
- "Seven checks by a Bash script, and a size budget" | src/releasegate/rootfs-check.sh:1 | live nginx: 8 of 8 checks pass
- "Five images with state, fixable advisories, size, platforms and digests" | src/releasegate/catalog.py:63 | live portfolio shows five rows

## Not run
- Docker build: not allowed on this machine; no docker command is printed.

## Pictures
- pending

## Unsure
- none
