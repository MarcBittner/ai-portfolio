# Claims

- "The model writes words only." | src/message.ts:39 | read writeMessage; runAgent in src/agent.ts makes no model call
- "The check matches keywords and digits, requires at least 40 characters and blocks cancel, churn and risk score." | src/message.ts:21 | planted draft gave all four reasons locally and on the live API; a free month and fifty dollars in words passed
- "Each offer shown is rejected and nothing ships." | src/agent.ts:66 | budget 0 on the live API: shipped 0
- "Scores 3,000 subscribers and lists the reasons that raise each score" | src/data.ts:36 | read scoreRisk; a year of tenure also lowers the score
- "Splits each group at random into two, measures who stayed and decides" | src/agent.ts:52 | local run: 96 treated and 102 held out
- "With a budget above zero, an offer ships when its lift over the held-out group scores at least 1.64, its cost fits the budget and the value kept exceeds the cost." | src/agent.ts:63 | node runAgent(7,400) and (7,5000)
- "Groups under 20 subscribers are skipped." | src/agent.ts:48 | read the code; four of five offers are listed
- "Subscribers at 25% or more count as at risk." | src/agent.ts:21 | live run: 921 of 3000

## Not run
- UI steps were walked on a local server. The live page did not load in the headless browser; its HTML equals public/index.html and its API gave the same answers, including a model-written message.

## Pictures
pending

## Unsure
none
