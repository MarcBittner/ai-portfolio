# Claims

- "A measured share can replace the guess." | src/roadmap/engine.py:121 | tests: measured total below assumed
- "Healthcare tickets stay off hosted models." | src/roadmap/api.py:80 | tests: model call raises if sent for the clinic
- "Identifiers are removed first." | src/roadmap/engine.py:23 | tests: name, account, email and phone removed
- "Risky tickets go to a person." | src/roadmap/engine.py:79 | tests: every such pilot row goes to a technician
- "The model cannot send a ticket anywhere." | src/roadmap/api.py:86 | tests: disagreement holds the ticket
