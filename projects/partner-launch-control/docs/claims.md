# Claims

- "Code decides the verdict." | src/partner_launch/launch.py:118 | local app gave NO-GO then GO; pytest 10 passed
- "Any failed criterion gives NO-GO." | src/partner_launch/launch.py:120 | local app, three failing criteria gave NO-GO
- "The memo rewrite is screened." | src/partner_launch/launch.py:135 | read of the acceptance test in memo
- "The model adds risks and does not remove them." | src/partner_launch/launch.py:58 | read of read_notes; pytest passed
- "An agent's order waits for approval." | src/partner_launch/agent.py:105 | local app and MCP call returned pending_approval
- "The one tool that writes is held, and the three that read need no approval, though each needs the right permission." | src/partner_launch/agent.py:15 | tool table read; price and deadline tools marked read
- "Some requests are refused before a model sees them." | src/partner_launch/agent.py:157 | guardrail runs first in handle; pytest passed
- "A signature that already got through is refused while your sandbox is kept." | src/partner_launch/platform.py:118 | local app replay gave 409
- "Simulates delivery of 120 events to a healthy or faulty receiver" | src/partner_launch/platform.py:150 | local app reported 120 events
- "Four tools, offered on the page and over the Model Context Protocol" | src/partner_launch/agent.py:15 | tools list read

## Not run
- Live address: none answers (taken down), so the Try it steps were walked on a local copy.

## Pictures
pending: no live address to take them from

## Unsure
none
