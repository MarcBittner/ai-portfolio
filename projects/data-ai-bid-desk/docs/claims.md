# Claims and where they are backed

- "The bid holds in 41% of cases, and the advice is Do not sign a fixed price yet, with three questions to ask first." | tests/test_api.py:26 | opened the page in the container: 41%, that advice, three questions
- "The bid now holds in 66% of cases, and the project gets cheaper, because the others spend fewer paid days waiting." | tests/test_api.py:28 | pressed Apply on the data engineer line: 41% became 66%, average cost fell by $18,300
- "The advice becomes Sign it, with limits in the contract, and names the limit on read access." | tests/test_api.py:33 | pressed 4 to 7 after the step before: that advice, read access 1 week or 3 weeks
- "The desk schedules the project once for each combination of answers and adds up the chances." | src/biddesk/engine.py:159 | odds worked out on paper in tests/test_engine.py:82; combinations that lead to the same task lengths share one schedule
- "If they would be broken in over 30% of cases, it advises paid discovery instead." | src/biddesk/engine.py:292 | the sample as opened: its best limits break in 55% of cases, and the advice is discovery
- "It combines at most three excluded answers, or two when a bid has over 400 combinations." | src/biddesk/engine.py:246 | read the code
- "It reads words, not meaning: a number written in letters or a false promise in other words gets past it." | src/biddesk/page.py:99 | checked two pages in the code, one with 'forty jobs' and one with 'we promise that it is right each time': both passed
- "Discovery questions are added until we would know the answer with 90% certainty, or no useful question is left." | src/biddesk/engine.py:273 | the sample as opened: three questions, 94%
