# Claims

- "Risk is not the same as worth acting on." | src/churndesk/service.py:88 | live: top risks were sleeping dogs with no incentive
- "An offer goes only to customers whose modelled gain is above its cost." | src/churndesk/service.py:88 | read customer_row()
- "The limit: the gain is an estimate for a group like them, not a measurement of one person." | src/churndesk/models.py:120 | read predict_uplift()
- "The offer is judged against a random half." | src/churndesk/data.py:46 | live uplift table
- "Offers went to a random half in week 8, and held-out customers in both halves are compared." | src/churndesk/service.py:110 | read uplift_table()
- "The limit: the groups are small and the data was made to have these effects." | src/churndesk/data.py:11 | read OFFER_EFFECT
- "Offers follow the likely reason." | src/churndesk/service.py:11 | read ACTIONS
- "A classifier chooses price, variety, delivery or life change. For customers worth an offer, each reason has its own action." | src/churndesk/service.py:11 | live at-risk rows
- "The limit: it learned from invented exit reasons." | src/churndesk/models.py:81 | read reason_data()
- "A new model must pass a gate." | src/churndesk/service.py:185 | live: retrain promoted v2; pytest
- "It needs a lower Brier score on the same held-out customers, compared to four decimals, and an AUC no more than about 0.01 worse." | src/churndesk/service.py:185 | read retrain()
- "The limit: passing means better than the old one, not good. The launch model's AUC was about 0.64." | src/churndesk/service.py:185 | live: model v1 AUC 0.642
- "Offering the 30% with the highest modelled uplift makes a small gain." | src/churndesk/service.py:125 | live: +$1.85 net per offer

## Not run

- `uvicorn` locally: the live demo and pytest were used.
- The Docker image build.

## Pictures

Pending; a script adds them.

## Unsure

None.
