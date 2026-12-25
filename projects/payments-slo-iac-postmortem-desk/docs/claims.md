# Claims

- "**An alert needs its long and short window at or over the line.** A fault that has ended does not page once the last hour is clean, even if the long average is high. One very bad hour can lift both windows and page." | src/sredesk/slo.py:50 | a series with a long window over and short window clear: page False
- "**The Terraform and the targets share one list of services.** The generated goals are computed from that list. The limit: each alert's condition is written as a comment, so these files are for reading and could not be applied." | src/sredesk/iac.py:16 | changed card-authorization target to 99.0 in Python: generated goal 0.99
- "**Plan differences come from comparing two lists.** The app compares what the code defines with an invented live state and the prepared changes show updates and removals. It does not run Terraform or read a real project." | src/sredesk/iac.py:59 | three plans on the live demo: none, one update, one destroy
- "**Burn figures in the timeline are computed from the same data as the targets.** The budget and failed request figures in the impact line are computed too. The causes and actions are written in advance." | src/sredesk/incident.py:72 | read; timeline on the live demo matched the burn rows
- "**The blame check is a word list.** It flags set phrases, and a plain name such as Dana followed by a verb such as "pushed". It misses other wording and can flag a word that is not a person." | src/sredesk/incident.py:87 | "Dana had pushed it" passed, "We changed the flag" flagged, "Dana forgot to check" flagged

## Not run

- `python3 -m venv .venv`: ensurepip is missing on this machine, so the environment was made with `uv venv`; the other lines of the block ran.
- The `git clone` line: a copy of the checked-out folder was used.

## Pictures

pending

## Unsure

none
