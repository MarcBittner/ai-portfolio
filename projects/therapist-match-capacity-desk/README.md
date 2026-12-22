# therapist-match-capacity-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://therapist-match-capacity-desk-demo.tanglement.dev

![member queue with assigned therapists](docs/screenshot.png)

An online therapy service has a queue of new members and only so many open therapist slots. Who should each person see? This demo ranks therapists for every member by the chance they keep coming, then fills the slots for the whole queue at once, so one person does not take the only therapist who suits someone else. All therapists, members and outcomes are invented.

## Try it

1. Press **Reset demo**. The top cards show 40 members waiting, 40 open slots, and how many the plan matches compared with first come, first served.
2. Click the first row of the member queue. You see how many therapists are licensed in that state and speak that language, the top five, and what raised or lowered each score.
3. Set **Therapist capacity** to **Half the open slots**. Only 7 slots remain, and the expected number who keep coming is higher than under first come.
4. Set it back to **Normal week** and press **Run 8 weeks**. The same arrivals are matched three ways. The integer program row has the most members who kept coming.
5. Under **Model releases**, choose **Boosted trees + session count** and press **Train and gate**. It scores an AUC of 1.0 and is rejected, because it uses a number that does not exist when a new member is matched.

## Why it is built this way

- **Retrieve, then rank.** Licence and language are hard rules, so SQL applies them first. No model score can put a member with a therapist who may not see them.
- **Assign the queue together.** A better score alone changes little when slots are scarce: in the simulation, the live model and hand-written rules do about equally well under first come. The gain comes from the integer program.
- **One feature function.** Training and serving build features with the same code, and the history feature only reads weeks before the holdout.
- **A gate, not a judgement call.** A new model goes live only if its inputs exist at match time, it is calibrated, and it beats the live model on held-out weeks. Adding a model is one line in `models.py`.

## Technical details

- Python 3.11, FastAPI, SQLite, NumPy, scikit-learn (logistic regression, gradient boosting, a small neural network) and SciPy `milp` for the integer program. One static HTML page.
- `world.py` invents the data with a hidden stay probability that models never see. `simulate.py` is a discrete event simulation: daily arrivals, members give up after 10 days, each match holds a slot for 28 days, and every policy sees the same arrivals and the same luck.
- Tests cover the retrieval SQL against the rule in Python, leakage into the history feature, a case where first come is provably worse, slot limits, the simulation's accounting and each gate rejection.
- Not included: sign-in, a database that survives restart (visitors share one in memory), real health data, language models, fine-tuning or reinforcement learning, and drift monitoring.
- The shares in the screen are estimates from invented data. They say nothing about real therapy.

```sh
docker build -t therapist-match . && docker run -p 8080:8080 therapist-match
```
