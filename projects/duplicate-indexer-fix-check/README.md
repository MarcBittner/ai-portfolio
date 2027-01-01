# Two copies of one indexer: is the fix safe everywhere?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://duplicate-indexer-fix-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Ansible core 2.19](https://img.shields.io/badge/ansible--core-2.19-EE0000?logo=ansible&logoColor=white)](https://docs.ansible.com/)

Servers run short of memory and disk because a second copy of one program was started by accident.
This page finds the extra copy, tries a fix, runs it with Ansible, and shows why a fix that suits one
server can break another.

**Live demo: [duplicate-indexer-fix-check.demo.tanglement.ai](https://duplicate-indexer-fix-check.demo.tanglement.ai)**

The six servers, their networks and their load are made up.

![Six servers, two of them short of memory and disk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/duplicate-indexer-fix-check/docs/screenshot.png)

## Try it

1. Read the table: server 3 and server 4 are red. Press **Find the cause on server 3**. You see memory, programs and folders by size, then the cause in one sentence.
2. Press **Try the fix without changing anything**. With **The older one** chosen, server 2 and server 5 would go dark. Choose **Same network, and no app is asking it**. It now says all six are safe.
3. Press **Fix server 3**. The extra program ends and the table moves.
4. Press **Fix the others**. Server 4 keeps its folder, because 14 records exist only there. **Fix the others, but break off halfway** kills the run first; press **Fix the others** again.
5. Press **Start it again as last time**: one indexer with the fixed name, two without. **Run the fix once more** reports `changed=0` on every server.

## What it does

| Part | What it does |
|---|---|
| Table and figures | Memory, disk and programs, read from the running programs and `du` |
| Try-out | `ansible-playbook --check` over all six, with the rule you choose |
| Fix | One server first, then two at a time |
| Start again | Renames the folder and starts it, with and without the fixed name |
| Reset sample data | Builds six fresh servers |

## Why it is built this way

- **The cause is reproduced, not drawn.** A start script follows Compose's naming rule and builds each server's history. [The same fault with real `docker compose up`](docs/compose-renamed-folder.txt) was recorded while building.
- **The rule reads only what a person could.** Network, requests answered and start time, never a stored answer.
- **No data goes unseen.** A folder is removed only when the copy that stays has every record in it.
- **A second run is safe.** The name is written first, and leftover folders are compared again. A run killed halfway and rerun ends like one whole run.
- **One failure stops the play.** With `serial: [1, 2]` and `max_fail_percentage: 0`, a server whose apps get no answer ends the run before the next group.

![The try-out naming the networks an unsafe rule would take offline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/duplicate-indexer-fix-check/docs/detail.png)

## Who runs it this way

- Docker: the [project name](https://docs.docker.com/compose/how-tos/project-name/) defaults to the folder name, and a top-level `name:` overrides it (the `-p` flag and an environment variable rank higher).
- Ansible: running a playbook [once or many times](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html) should give the same outcome, but not all playbooks behave this way, so this one is tested.
- Ansible: [`serial` with a list](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html) runs one server first, then larger groups.
- Linux: [`MemAvailable`](https://docs.kernel.org/filesystems/proc.html) estimates what new programs can use without swapping, and counts that some cache is needed.

## Architecture

```mermaid
flowchart LR
  B[Page] --> A[FastAPI]
  A --> S[sets.py: six server folders per visitor]
  S --> P[indexer.py programs]
  A --> N[ansible-playbook fix.yml]
  N --> M[library modules and rules.py]
  M --> P
  S --> C[compose.py: start script]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Fix | ansible-core 2.19, local connection, one folder as one host |
| Servers | Small Python programs that hold memory, write blocks and answer on a port |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Linux (the figures come from `/proc`) and Python 3.11.

```bash
cd projects/duplicate-indexer-fix-check
python3.11 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m dupfix
```

Then open http://localhost:8080. [The playbook](ansible/fix.yml) is short.

## Technical details

- **Privacy:** no sign-in, no typed text. One cookie holds a random set number for a day.
- **Limits:** three sets at a time, one Ansible run at a time, a set ends after 10 idle minutes. When all are taken, a set nobody pressed anything in gives up its place after 30 seconds; else a saved run is shown, named as saved.
- **Data:** program memory and folder sizes are measured. Totals, system use, cache and disk size are set, in MB where a real server has GB.
- **Cost:** under a 512 MB limit on one CPU, one visitor peaked at 275 MB and three at 451 MB. A run took 5 to 16 seconds.
- **Tests:** try-out against real run, second run, broken run, failed server, moved fault, no leftover programs.
- **Assumption:** apps keep asking the address they were given, so stopping that copy takes the network offline.
- **Left out:** Docker itself, a terminal, alerts, a login, other causes of memory use.
- **Main choice:** decide by requests answered. Not taken: by age, which is wrong on two of the six servers.
- **At ten times the size:** 60 servers need SSH instead of local folders, larger groups, and record comparison by ranges or checksums instead of line by line.
- **People's data:** the app keeps none. Whoever hosts it still answers for what their web server logs.
