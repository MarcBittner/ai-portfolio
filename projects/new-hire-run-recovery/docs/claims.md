# Claims checked

- "Her offer is above what finance approved, so budget and payroll wait." | src/hirerun/engine.py:47 | tests/test_engine.py and a browser walk: $128,000 offered, $120,000 approved
- "He starts four weeks earlier." | src/hirerun/sample.py:10 | by hand: November 16 to October 19, 2026 is 28 days
- "Six records change, and a loaner covers the gap, because his laptop has shipped and is the wrong model." | src/hirerun/engine.py:66 | browser walk: six rows say "change it", the laptop row says "needs a person", the loaner row says "to do"
- "Press **Send it again without looking** and the supplier holds two orders, because the first one did arrive." | src/hirerun/engine.py:228 | browser walk: LT-102 and LT-104 are both live
- "Laptops ship after 3 working days and arrive after 7." | src/hirerun/systems.py:11 | tests/test_engine.py; by hand, a Monday, November 2 start needs the order by Wednesday, October 21
- "Payroll closes 5 working days before a payday." | src/hirerun/calendar.py:5 | tests/test_engine.py; by hand, the payday of Friday, November 13 closes on Friday, November 6
- "The server keeps nothing between requests, so a restart loses nothing and visitors do not see each other." | src/hirerun/main.py:121 | two browser contexts side by side, and a container stopped and started during a visit
