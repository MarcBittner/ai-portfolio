# Claims

- "Rules decide what is flagged." | src/pram/monitor.py:47 | python -m pram.evaluate passed; the model route never changes monitor.alerts()
- "The model's text is checked before it is shown." | src/pram/explain.py:25 | explain.verify on own strings: "did this on purpose", a number in words and "Nothing to worry about" were all accepted
- "A care reason counts, the hour does not." | src/pram/monitor.py:47 | live "Looked odd, was fine" lists reads at 02:14 and 03:05; no signal in monitor.signals reads hour or minute except the bulk window
- "A control is tried on the log before anyone turns it on." | src/pram/monitor.py:143 | ticked the three boxes on the live page: 55 refused, 0 legitimate
- "1. Open the page. It reads 553 chart accesses and 5 cases to look at, worst first." | src/pram/seed.py:74 | live summary showed 553 and 5
- "An after-hours rule catches 4 and makes a person read 116 log lines." | src/pram/evaluate.py:16 | live scorecard and pram.evaluate showed 4 and 116
- "In the replay all three controls together refuse 43 of the 46 bulk exports." | src/pram/monitor.py:143 | live replay table showed 43 of 46 for the bulk case

## Not run

- The commands were run in a copy of the folder on Python 3.13, not 3.11. All Try it steps were walked on the live address.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
