# From a signed proposal to a client that is ready on Monday

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://signed-proposal-monday-setup-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
![Claude, recorded answers](https://img.shields.io/badge/Claude-recorded_answers-D97757)

A client signs on Friday, and someone who runs operations has to set up billing, email and files by Monday.
This page reads the signed proposal and prepares all of it, or says which one question is still open and who answers it.

**Live demo: [signed-proposal-monday-setup-demo.tanglement.dev](https://signed-proposal-monday-setup-demo.tanglement.dev)**

The firm, clients, staff, prices and all figures are made up. Nothing is sent.

![A signed proposal set up: three parts ready, one waiting](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signed-proposal-monday-setup/docs/screenshot.png)

## Try it

1. With **Tallowmere Food Bank** chosen, press **Set this client up**. You read "Three of four are ready; the mailbox waits for Dana, since the proposal names no person at the client."
2. Open **Invoices**. Twelve invoices add up to $30,300.00. Press **Fee table: show the sentence** to see the line they rest on.
3. Choose **Vellichor Community Choir** and press **Set this client up**. The invoices wait: the proposal states two fees. Under **Change one fact**, pick **Monthly fee in dollars**, type 1350 in **New monthly fee** and press **Apply the change**. All four are ready, and twelve invoices add up to $16,200.00.
4. Choose **Brindlewick Night Shelter**, press **Set this client up** and open **Client folder**. The plan is refused: it would also open another client's files and payroll. Pick **One person on the team**, take off Andre, put on Jonah and press **Apply the change**.

**Show me in 4 steps** walks the last case. **Reset sample data** goes back to the first visit.

## What it does

| Part | What it does |
|---|---|
| Contract record | Start, end, renewal date and the last day to say it should not renew |
| Invoices | The first twelve, with dates and amounts, and their sum against the contract total |
| Shared mailbox | One inbox for the team, and who may read it |
| Client folder | Who can open it, including access passed down from folders above |
| One line for the president | Minutes per client by hand and this way, against a 30 percent goal |
| The count | The same code run on 40 made-up proposals, 14 with a trap |

Commands are marked "prepared, not sent: no account is connected". Facts link to their sentence.

## Who runs it this way

The commands follow the vendors' public documentation. The documentation sites could not be opened from the build machine; these pages were read as search excerpts on 1 January 2027.

- HubSpot [deals](https://developers.hubspot.com/docs/api-reference/latest/crm/objects/deals/guide), [line items](https://developers.hubspot.com/docs/api-reference/latest/crm/objects/line-items/guide) and [association types](https://developers.hubspot.com/docs/api-reference/crm-associations-v4/guide)
- Exchange Online [New-Mailbox](https://learn.microsoft.com/en-us/powershell/module/exchangepowershell/new-mailbox?view=exchange-ps) and [Add-MailboxPermission](https://learn.microsoft.com/en-us/powershell/module/exchangepowershell/add-mailboxpermission?view=exchange-ps)
- Microsoft Graph [create folder](https://learn.microsoft.com/en-us/graph/api/driveitem-post-children?view=graph-rest-1.0), [invite](https://learn.microsoft.com/en-us/graph/api/driveitem-invite?view=graph-rest-1.0) and [list permissions](https://learn.microsoft.com/en-us/graph/api/driveitem-list-permissions?view=graph-rest-1.0)
- The Graph [permission page](https://learn.microsoft.com/en-us/graph/api/resources/permission?view=graph-rest-1.0) says business document libraries do not return `inheritedFrom`. So this app works out passed-down access from the folder tree itself.

## How the AI is kept honest

- **No sentence, no fact.** A model read each proposal once, while this was built. Code keeps a fact only if its quoted sentence is in the proposal letter for letter (line breaks aside) and the value can be read in it.
- **A gap is a question.** A missing or doubled fact stops only the part that needs it, and names who answers.
- **Code does the money.** Share of days, a split set-up fee, a price rise, a quarter's discount and a leap-year February are rules with tests. The total is also counted a second way.
- **Access is checked after planning.** The app works out who could open each folder and refuses a plan that lets anyone newly into another client.
- **The count can fail.** It compares each result with an answer key written before the code. It shows 31 set up without a touch, 9 stopped with a question and 0 wrong. The first two prompts read a client's contact as firm staff in 5 and then 2 proposals. The final prompt was tuned on these 40, so 0 wrong is not a score on unseen papers.

![A refused folder plan with the folders it would open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/signed-proposal-monday-setup/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  P[40 proposals] -. once, while building .-> M[Claude model]
  M --> R[recorded answers]
  B[Page] --> A[FastAPI]
  R --> F[facts.py: sentence check]
  P --> F
  A --> F --> S[setup.py]
  S --> I[billing.py]
  S --> X[access.py]
  S --> C[commands.py]
  A --> N[count.py]
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | Text and JSON files in the image, no database |
| AI | Recorded answers of a Claude model, no call at run time |
| Tests | pytest, ruff, and the HubSpot Python client to check request bodies |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/signed-proposal-monday-setup
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m mondaysetup
```

Then open http://localhost:8080. `python tools/record.py` records the answers again with the `claude` command line tool.

## Technical details

- **Privacy:** no sign-in, no upload, no cookie, nothing stored. Your change travels with each request, so visitors do not see each other's.
- **Limits:** you can pick a start date in 2027, a fee from $100 to $100,000, or swap one person.
- **Data:** five proposals on the page, 40 in the count, each about one page. The existing client folders and their access are fixed made-up lists.
- **Tests:** billing, access, sentence check, commands and count.
- **Assumptions:** minutes by hand and this way are stated on the page, not measured. A deal stage called `closedwon` and `{...}` folder and deal IDs differ in a real account.
- **Left out:** sending anything, a pipeline board, staffing charts, extra hours actually worked, and advice on the contract.
- **Main choice:** code computes dates, money and access. Not taken: asking the model for the schedule, which could not be checked line by line.
- **At ten times the size:** read the real folder permissions from Graph, cache the count, and keep records in a database.
- **Real data:** papers hold people's names. Where they are kept and the duties on them depend on the host, the contracts and local privacy law, which this demo does not assess.
