# Claims

- "Code decides, the model only words it." | src/valpipe/api.py:28 | note added after the verdict; live demo
- "The verdict comes from fixed limits on missing bedrooms, living area units, drift and back-test results." | src/valpipe/pipeline.py:9 | live demo: six feeds gave publish, warning and hold
- "A feature must exist at valuation time." | src/valpipe/gate.py:23 | live demo, listing price blocked
- "An overall score is not enough." | src/valpipe/gate.py:29 | live demo, area N4 fell to 0%
- "six prepared batches go through standardize, contract check, grouping, drift and back-test." | src/valpipe/scenarios.py:1 | counted FEEDS
- "three prepared prototypes are compared with the current model, by area." | src/valpipe/scenarios.py:18 | counted CANDIDATES
- "Five stages are listed and the decision is publish." | src/valpipe/pipeline.py:90 | live demo Normal day
- "The contract stage fails on the median living area, the back-test shows 0.0% of sales within 10% of price, and the day is held." | src/valpipe/data.py:30 | live demo
- "The model is trained on 800 generated sales and compared on 500 held out." | src/valpipe/pipeline.py:15 | read in code
- "A daily batch has 300 sales before any repeats." | src/valpipe/pipeline.py:77 | live demo: 300 sales kept

## Not run

Nothing: the Try it steps were walked on the live demo, the commands in a new virtual environment.

## Pictures

Pending.

## Unsure

Nothing kept.
