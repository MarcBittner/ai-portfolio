# Claims checked for the README

- "On the Investigate tab, a score of 70 or more is malicious, 15 or less is benign, and the rest go to a person." | src/socagent/agent.py:49 | investigated the eight signals: 120, 155 and 125 malicious; 30 and 45 to a person; three benign.
- "It gets the verdict and up to five findings, each with one id." | src/socagent/narrate.py:38 | read summarise(): the prompt is built from the verdict and finding claims.
- "A wrong citation can reject the summary." | src/socagent/narrate.py:25 | pressed Simulate a wrong model on the live demo: the text citing E99 was rejected.
- "A simple pattern looks for wording that contradicts a malicious verdict." | src/socagent/narrate.py:27 | check("Totally harmless. Nothing happened [id].") returned no objection; "It is benign [id]." was caught.
- "The toolbox is bound to the signal's customer and refuses a request naming another." | src/socagent/tools.py:15 | pressed the button on the live demo: refused; the test covers it.
- "There is no sign-in, so a visitor can open each signal." | src/socagent/api.py:80 | opened signals of several customers on the live demo without signing in.
- "It takes at least 20 such decisions on that kind of signal with none wrong." | src/socagent/evaluate.py:57 | the live table: mailbox rules show 16 actions and "analyst reviews" under Acting.
- "Eight signals with verdict, scope, findings, timeline, summary, tool calls and audit trail" | src/socagent/world.py:105 | counted on the live demo.
- "Replays four proposed changes on 222 labelled cases" | src/socagent/evaluate.py:10 | the live table says 222 labelled cases.

## Not run

Nothing in Try it was skipped. All steps were pressed on the live demo.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp later.

## Unsure

Nothing.
