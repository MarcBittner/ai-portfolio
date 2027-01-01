# Check a document set before it goes to the other side

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://document-production-release-check-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

Documents sent to the other side of a dispute cannot be fully taken back, and someone has to say yes or no. This app checks one set first: is every file accounted for, how much was missed, and is legal advice
about to leave.

**Live demo: [document-production-release-check-demo.tanglement.dev](https://document-production-release-check-demo.tanglement.dev)**

The dispute, the people, the documents and all figures are invented.

![The answer and its three reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/document-production-release-check/docs/screenshot.png)

## Try it

1. Keep **people read the top 4,000** and press **Check before sending**. The answer starts "Not yet": 2 documents hold legal advice, 2 more need a lawyer, and about 59 of 100 relevant documents were found.
2. Choose **the top 6,500** and check again. About 78 of 100 are found, cost goes from $37,000 to $47,000, and the missed-too-much reason is gone. The top 10,000 finds about 89 and costs $61,000, over the $55,000 budget.
3. Under **Held back for the company's lawyer**, press **Compare the two texts** on a held e-mail. The shared words are marked. Press **Keep it back** or **Send it** on all four. Then **Download the set** works.
4. Under **Where every file went**, press **could not be opened**. It lists 37 files that processing dropped without a word.

**Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Answer | "Not yet" with reasons, or no further stop found with the open item named. It never says a review passed |
| Every file | 24,000 files, one place each |
| What was missed | A blind sample of 3,000, the share found with a range, and the missed documents, new ones first |
| Legal advice | Holds an e-mail with its attachments until the company's lawyer decides, and records the decision |
| The set | A load file and a list of what is kept back, only when nothing is held |
| Traps | 33 hand-labelled cases, with advice let through and harmless documents stopped |

## Why it is built this way

- **Lost files are found by identifier, not by total.** Processing drops 37 files and unpacks 37 new ones, so 24,000 in and 24,000 out agree. The check compares the two lists of identifiers.
- **Missed documents are measured by sampling.** 500 found, 500 turned down and 2,000 never read are mixed, and the formula of a court protocol gives the share found. The 95% range is a stratified bootstrap. A test of 1,000 simulated draws holds the truth 93 to 97 times in 100.
- **Advice is searched inside text, not by file copy.** Runs of five words from what is kept back are looked for in everything going out. Half or more stops it. A public press release and common footers are removed first.
- **Code holds, a lawyer decides.** It also holds an unopened attachment written by the lawyer, and a scan with no text. A lawyer's advice that a reader opened and misjudged, and that stands nowhere else, would not be caught.
- **The checks never see the true labels.** A test builds the data without them and gets the same places and holds.

![A held e-mail beside the advice it quotes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/document-production-release-check/docs/detail.png)

## Who runs it this way

These public documents shape the design. The build machine could not open them, so check each before relying on it.

- [A court order of January 2018](https://cloudninedisco.wpengine.com/wp-content/uploads/2018/07/In-re-Broiler-Chicken-Antitrust-Litig._2018-07-19-20_22_07-0400.pdf): the sample sizes, the blind expert, the formulas, and 70 to 80 percent as consistent with an adequate review but not the only sign. It was made for one case and is not general law.
- A widely used review product runs a [sample below the cutoff](https://help.relativity.com/Server2024/Content/Relativity/Active_Learning/Elusion_Test.htm) and [reports the share found with a range](https://help.relativity.com/Server2024/Content/Relativity/Active_Learning/Project_Validation_Statistics.htm).
- [Civil procedure rule 26](https://www.law.cornell.edu/rules/frcp/rule_26): say what is kept back without revealing it. [Evidence rule 502](https://www.law.cornell.edu/rules/fre/rule_502): reasonable steps against disclosure by mistake.
- [A federal agency's data delivery standards](https://www.cftc.gov/media/14201/enfdatadeliverystandards061026/download): a public example of the load file form.

## Architecture

```mermaid
flowchart LR
  G[gen.py: invented files] --> B[build.py: process, rank, compare, sample]
  B --> D[(SQLite)]
  P[Page] --> A[api.py: FastAPI]
  A --> C[checks.py: places and holds]
  C --> E[estimate.py: share and range]
  C --> D
  A --> Z[produce.py: the download]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| First review | scikit-learn: TF-IDF and logistic regression, taught on 800 coded files. Not a language model |
| Data | SQLite, made at build time with a fixed seed |
| Numbers | NumPy |
| Tests | pytest, ruff |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/document-production-release-check
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m sendcheck
```

Then open http://localhost:8080. The first start builds the data.

## Technical details

- **Privacy:** no sign-in. A random cookie keeps each visitor's decisions in memory only. No file is uploaded.
- **Limits:** the sample does not look at files with no search word. The range covers sampling chance, not a wrong expert. The word matching misses advice that was reworded.
- **Data:** true labels stand in for the expert reading the sample, and for nothing else.
- **Tests:** places, leaks, traps, the download and visitor separation.
- **Assumptions:** $4 for each reading by a person and $9,000 hosting. These are not market prices.
- **Left out:** a chat with the documents, a model that decides privilege, a budget board and a screen for each processing step.
- **Main choice:** fixed rules and text matching hold documents. The option not taken was a model judging privilege, which could not be checked the same way.
- **At ten times the size:** ranking and comparison move to batch jobs, and decisions move to a database.
- **Real matters:** the mail holds personal data. Privacy law, court orders and client instructions would set where it is held.
- **Not legal advice.**
