# Claims in the README

- "The chance comes from playing the plan, not from adding up estimates." | src/rescuedesk/engine.py:148 | tests/test_engine.py compares finish days with plans worked out on paper
- "The spread is the squad's own record." | src/rescuedesk/engine.py:24 | 7 finished items give the default, 10 give the own record; the page names the source
- "A change is judged by what it does to the other dates too." | src/rescuedesk/advice.py:140 | sample: "first" takes the replay promise from 83% to 70% and is marked as a cost
- "All three dates hold again." | tests/test_advice.py:161 | the guided path against the running container: 81%, 95%, 97%
- "The alert goes to 82%." | tests/test_advice.py:161 | pressed "Make this change" in the browser: 64% became 82%
- "The Data platform team is now 5 days later and the alert drops to 56%." | tests/test_advice.py:161 | pressed "Report the delay" in the browser: 82% became 56%
