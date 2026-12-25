# Claims

- "The verdict on shipping comes from the split test." | src/menurank/retention.py:57 | read of experiment(); live walk
- "Ranking scores do not decide it." | src/menurank/retention.py:57 | read of the verdict code
- "The limit: a small group can say ship by chance." | src/menurank/static/index.html:41 | live: third press at 200 per arm said ship, the first said keep running
- "The tested week is held out from the ranker." | src/menurank/service.py:13 | pytest test_training_never_reads_the_test_week passed
- "Its orders are left out of training and of the history used to score it." | src/menurank/service.py:13 | read of Service.__init__
- "The personalised list caps dishes per cuisine." | src/menurank/service.py:26 | live walk step 1
- "The limit: the scores and the retention test use the ranking without the cap." | src/menurank/service.py:51 | read of evaluation() and experiment()
- "Reasons and drivers are associations." | src/menurank/ranker.py:48 | read of explain() and churn_drivers()
- "2. Press **Run the offline evaluation** to compare random, most popular and personalised ranking on week 8." | src/menurank/service.py:61 | GET /api/evaluation on the live demo: tested_on_week 8
- "Press **Run the offline evaluation** to compare random, most popular and personalised ranking on week 8." | src/menurank/service.py:61 | GET /api/evaluation on the live demo
- "**Data:** built from a fixed seed, with 5,000 subscribers, 36 dishes on each weekly menu and 8 weeks." | src/menurank/data.py:14 | read of constants; live evaluation
- "Data: built from a fixed seed, with 5,000 subscribers, 36 dishes on each weekly menu and 8 weeks." | src/menurank/data.py:14 | read of constants
- "A logistic regression on six features." | src/menurank/ranker.py:8 | read of FEATURES
- "Model: a logistic regression on six features." | src/menurank/ranker.py:8 | read of FEATURES
- "Otherwise the group size is compared with what a 4-point lift would need." | src/menurank/retention.py:49 | read of experiment()

## Not run

- Nothing in Try it was skipped.

## Pictures

- Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

- None.
