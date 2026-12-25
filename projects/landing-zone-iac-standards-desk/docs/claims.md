# Claims

- "One rule set checks three things." | src/lzdesk/standards.py:39 | live page: gate results on the sample modules and the plan
- "The limit: the web page does not run the remote state rule on pasted code." | src/lzdesk/standards.py:69 | page posts root false; planner calls report with root true
- "An error blocks, a warning does not." | src/lzdesk/standards.py:116 | read report()
- "Addresses are computed, then checked for overlap." | src/lzdesk/landing.py:18 | live page: no overlap true
- "The check needs no Terraform program." | src/lzdesk/hcl.py:59 | lint of a resource inside a block comment gave IAC005
- "Rules: nine" | src/lzdesk/standards.py:13 | read RULES

## Not run

- `pip install` was run as `uv pip install -e ".[dev]"`.
- Terraform was not run on the generated code.

## Pictures

Pending.

## Unsure

None.
