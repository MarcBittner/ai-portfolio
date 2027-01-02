# Find ten website visitors who will act like this one

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lookalike-visitor-finder-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)
[![JAX](https://img.shields.io/badge/JAX-CPU-5E97F6)](https://github.com/jax-ml/jax)

Someone who builds an audience for an advertiser picks a visitor who is about to buy a used car, and wants
ten more like them. This page finds the ten twice: with a simple count of pages and words, and with a trained
model. Then it shows who was right.

**Live demo: [lookalike-visitor-finder-demo.tanglement.dev](https://lookalike-visitor-finder-demo.tanglement.dev)**

All visitors, sites, page titles and figures are made up.

![Two lists of ten visitors, one from each method](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lookalike-visitor-finder/docs/screenshot.png)

## Try it

1. Leave **Visitor** on Visitor 1 and **last 3 pages**. Press **Find the ten most alike**. The count finds 10 of 10, the model 8.
2. Press the first visitor under **Simple count**. You see which of the three pages made the two alike.
3. Choose Visitor 2, set **last 10** and press the button again. Now the model finds 10, the count 8.
4. Open **How this was tested**. Over all visitors asked about, the count is ahead.

**Show me how, in 4 steps** walks through the page. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| Visitor and amount known | One of eight prepared visitors, with the last 3, last 10 or all pages |
| Two lists | Ten nearest of 4,000 visitors by each method, marked with what each did in the week after |
| The sentence above | Which method found more for this visitor, then how both do over many visitors |
| Pages that made them alike | Each page is left out in turn; those whose absence lowers closeness most are named |
| How this was tested | Both methods at 3, 10 and all pages and for rare hobbies, with a 95 percent range |

## The result

| Pages known | Simple count | Trained model | At random | Model minus count, 95% range |
|---|---|---|---|---|
| Last 3 | 7.13 | 6.67 | 0.37 | -0.71 to -0.21 |
| Last 10 | 8.11 | 7.35 | 0.37 | -0.96 to -0.54 |
| All | 8.18 | 7.64 | 0.37 | -0.77 to -0.32 |
| Rare hobby pages | 7.57 | 4.86 | 0.37 | -3.57 to -1.87 |

Numbers are how many of ten did the same thing, over 425 visitors (46 for rare pages). The model is the mean
of three training seeds. It wins for some single visitors and nowhere on average, so the rule for choosing a
method came out as: always count. Made-up visitors show how the test is run, not which method wins on real ones.

## Why it is built this way

- **The generator was frozen first.** Its hash is stored with the results and a test compares them.
- **Nothing leaks.** People are split before fitting, both devices of one person together. The week asked about is never a page. Word weights come from training visitors only. Five tests hold this.
- **The count is not a straw man.** It is TF-IDF with newer pages counting more, and got five tries, as many as the model.
- **The reason is measured.** Pages are left out and closeness computed again, the same way for both methods. A test shows that named pages matter more than other pages.
- **Several devices learn the same as one.** Each device must see the others' visitors as wrong answers, and the gradient must flow back through that exchange. A test checks two devices of 8 against one of 16; another shows that a gather without gradient changes the gradients while the loss looks right.

![The pages that made two visitors alike](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lookalike-visitor-finder/docs/detail.png)

## Who runs it this way

- [PinnerFormer](https://arxiv.org/abs/2205.04507): a user representation from recent actions, trained to predict long-term engagement.
- [A look-alike model in a recommender](https://arxiv.org/abs/1906.05022): audiences are widened from seed users.
- [Contrastive learning on behaviour sequences](https://arxiv.org/abs/2010.14395) and [self-attention on action sequences](https://arxiv.org/abs/1808.09781), where simple methods do best on very sparse data.
- [A study of neural recommenders](https://arxiv.org/abs/1907.06902): the reason for a tuned simple method.
- [open_clip's loss](https://raw.githubusercontent.com/mlfoundations/open_clip/main/src/open_clip/loss.py): averaging over processes gives the whole-batch result when shares are equal.

Only the last link was opened while building. The others could not be reached, and their lines follow the plan.

## Architecture

```mermaid
flowchart LR
  G[world.py: made-up visitors] --> T[looktrain: JAX, two CPU devices]
  T --> W[weights and results files]
  B[Browser] --> A[FastAPI]
  A --> C[count.py: TF-IDF]
  A --> N[net.py: model in NumPy]
  W --> A
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Both methods, live | NumPy |
| Training, only while building | JAX on the CPU |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11.

```bash
cd projects/lookalike-visitor-finder
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m lookfinder    # http://localhost:8080
```

To train again: `pip install -r requirements-train.txt`, then with `PYTHONPATH=src` run
`python -m looktrain.tune_count`, `python -m looktrain.train a` (also `b` to `e`),
`python -m looktrain.evaluate choose`, `python -m looktrain.train d --seed 2` and `--seed 3`,
and `python -m looktrain.evaluate test`.

## Technical details

- **Data:** 8,000 visitors to train, 1,000 to choose settings, 4,000 to be found, 1,000 to ask about. About 40 sites, 42 days. Twelve possible next steps. A third or so of pages are noise.
- **Hard cases:** one plan in different words, the same paperwork before and after a purchase, shared devices, heavy readers, rare hobbies.
- **Topics left out:** health, children, faith, politics and money trouble, which an audience firm must not build lightly.
- **The eight visitors:** for each of the first eight plans, the lowest-numbered visitor to ask about who did it. Fixed before training.
- **The model:** 91,904 weights. A page is the mean of its title's word vectors plus the day gap, then two transformer layers, 64 wide. It learns without labels to match a history with the same visitor's following week.
- **Model settings tried** (batch, rate, temperature; mean of ten on the choosing visitors): a 256, 0.003, 0.1: 7.23. b 256, 0.003, 0.05: 6.83. c 256, 0.003, 0.2: 7.14. d 256, 0.001, 0.1: 7.38 (chosen). e 512, 0.003, 0.1: 7.26.
- **Count settings tried** (half-life in days, log, word weight): 14, yes, 1: 7.55. 7, yes, 1: 8.04. 28, yes, 0.5: 7.13. none, yes, 1: 6.51. 7, no, 0.5: 8.07 (chosen).
- **One change after a first look:** the cut for a rare page moved from 1.5% to 0.8% of training visitors, because the first marked over half of all visitors. The winner did not change.
- **Framework:** the plan was PyTorch. Its CPU build could not be downloaded while building, so JAX is used, with two simulated CPU devices.
- **GPUs:** none used. Mixed precision, throughput and network cost would need to be measured there.
- **Repeatability:** promised only on one machine with the same versions.
- **Privacy:** no real person's data, no uploads, no sign-in, nothing stored. Real browsing data would be personal data, and the legal duties on it would have to be read first.
- **Left out on purpose:** searching in plain words, a map of dots, a vector database, chat, generated text, uploading visitors, a dashboard, ad prices.
- **At ten times the size:** an approximate nearest-neighbour index and training on real devices.
- **Main choice:** test on made-up visitors with known outcomes. Not taken: public click logs, which cannot be shown visitor by visitor here.
