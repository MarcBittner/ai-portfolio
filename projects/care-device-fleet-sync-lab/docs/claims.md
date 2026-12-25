# Claims in the README

- "The cloud accepts a command and the sensor collects it later." | src/devsync/sim.py:59 | live page: commands waited for offline sensors, then drained after Restore network
- "When a sensor connects it takes up to 20 on a good link, 3 on a thin one and 2 on a flaky one." | src/devsync/sim.py:6 | read LINKS and _session()
- "A redelivered command that is still valid is acknowledged without being run again." | src/devsync/sim.py:101 | live page: Duplicates suppressed 14 and Applied twice 0; unticked, Applied twice 8
- "An expired command is not run when a sensor collects it." | src/devsync/sim.py:93 | read the order in _session(): expiry is tested before apply
- "a command that did run but lost its ack can also be counted as expired" | src/devsync/sim.py:93 | World with validity 1: four sensors counted ttl_expired had already applied it
- "Failures are grouped by root cause." | src/devsync/sim.py:128 | live page: four rows with events, devices and communities
- "No bayview sensor is online and its commands wait." | src/devsync/sim.py:122 | live page: bayview online 0, 27 waiting
- "This app simulates that for 120 sensors in five communities." | src/devsync/sim.py:36 | read World(n=120) and REGIONS
- "the page resets with seed 7" | src/devsync/static/index.html:66 | read reset()

## Not run

- The Run it commands were run in a copy of the project folder outside the repository, with a different port.
- `docker build`: the README prints no Docker command.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
