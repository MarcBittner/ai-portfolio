# Claims, for the reviewer

Everything was run on a local copy with Python 3.11, because this session's network blocks the live address. "Browser" means Chromium against that local copy.

- "A fix is tested on a copy of the network." | src/privpath/changes.py:133 | Ran all eight fixes in a row, then traced each ticket again: still blocked at the same step.
- "Limit: there are two prepared fixes for each ticket, and the page has no field for a fix of your own." | src/privpath/changes.py:63 | Browser: two fix buttons on each of the four tickets.
- "A fix that works can still be refused." | src/privpath/changes.py:146 | Ran the quick fix of each ticket: INC-4182, 4190 and 4203 connect and are refused. INC-4217 is refused and does not connect.
- "In three of the four tickets the quick fix connects and is refused anyway." | src/privpath/changes.py:130 | Same run as the line above.
- "A rule that names the whole internet as 0.0.0.0/0 instead of a star gets past it." | src/privpath/changes.py:141 | Added a rule from 0.0.0.0/0 to 0.0.0.0/0 on all ports as a fix for INC-4203: approved, no failed check.
- "The trace stops at the first block." | src/privpath/engine.py:71 | Each ticket has one failed step, and it is the last one shown.
- "Limit: a second fault further along stays hidden until the first is fixed." | src/privpath/engine.py:71 | Took the inbound allow rule out as well on INC-4182: the trace shows DNS only. With the DNS link added it shows Destination NSG.
- "The same check runs as a command." | src/privpath/gate.py:11 | `python -m privpath.gate INC-4182 quick` exits 1, with `private` it exits 0.
- "The connection would now work, but the page says "Gate refused" and marks three checks as failed." | src/privpath/static/index.html:39 | Browser: failed are internet to the vault, development to the vault, and no public access.

## Not run

- The Try it steps on the live address: this session's network refuses it. The same steps were done in a browser on the local copy, and the results in the README come from there.
- `terraform validate` on `terraform/`: Terraform is not installed here. The README does not say it validates.
- The sample GitLab pipeline: it needs a GitLab runner. The README calls it a sample.

## Pictures

- `docs/main.webp`: pending. Screen to take: the page as it opens on INC-4182.
- `docs/after.webp`: pending. Screen to take: INC-4182 after Enable public access on the vault, with the refused verdict and the check list.

## Unsure

- None.
