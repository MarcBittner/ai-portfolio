# What stands behind the README

- "A change must be backed by a quote." | src/showchange/check.py:67 | `pytest tests/test_reader.py -k "refused or one_number"` and a stub model that submits 61 for 16 and is sent back
- "It goes ahead alone only on words it knows." | src/showchange/check.py:34 | `pytest tests/test_reader.py -k "alone or politeness or long_quote"`. Before the list existed, "Add 2 hazers. Cancel the whole order." went through alone
- "An email does not raise the agent's rights." | src/showchange/plan.py:216 | `pytest tests/test_plan.py -k fixed_rules`, with each limit at its loosest
- "It works without a model." | src/showchange/model.py:154 | `pytest tests/test_model.py`, and the container with no address, a dead address and one that answers 500
- "Columbus is 12 profiles short, and a $1,400 truck from Atlanta is over the agent's $1,000 limit." | src/showchange/sample.py:22 | by hand: 72 owned, 48 on this order, 20 at another show, 4 free, 16 asked for
- "The new plan needs a $2,600 truck from Denver." | src/showchange/catalogue.py:59 | by hand: Atlanta 14 - 10 = 4, fewer than 12. (4,320 - 2,600) / 4,320 = 39.8%
