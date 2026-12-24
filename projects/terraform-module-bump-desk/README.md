# Terraform Module Bump Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://terraform-module-bump-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Infrastructure teams share building blocks called modules. When a new module version only renames things, Terraform
can still plan to delete the live database and create an empty one. This app reads those plans, finds what is only
renamed, writes the code that keeps it, and holds back what would really be lost.

**Live demo: [terraform-module-bump-desk-demo.tanglement.dev](https://terraform-module-bump-desk-demo.tanglement.dev)**

The estate is invented. The plans in it are real output of Terraform and Terragrunt.

![The release on hold, with units in apply order and the open question on two keys](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-module-bump-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. As first planned, the module version destroys 25 live objects. The unit `keys` is open and on hold: two encryption keys look the same.
2. Pick the wrong pair on purpose: choose `aws_kms_key.primary` for `this["database"]` and `aws_kms_key.secondary` for `this["queues"]`. Press **Re-plan**, which names keys and network. Terraform reports no changes to live objects. `keys` still stays on hold, and the page shows that the next plan would replace a database.
3. Press **Use the suggested pairs**. The older plan no longer counts, so `keys` needs a new one.
4. Open `audit-db` and press the blue button, **Keep** `storage_encrypted`.
5. Press **Re-plan** three times, until all 6 units may apply. Press **Download the change**.

## What it does

| Part | What it does |
|---|---|
| Headline | Counts the live objects the first plans destroy, how many are only renamed, and names the next step |
| Units | Every Terragrunt unit in apply order: *Hold*, *Re-plan needed*, *Waits* or *May apply* |
| Unit | Old and new address, why they are the same object, what a delete costs |
| Questions | Objects that look the same in the plan, with who uses each one today |
| Second plan | The checks a new Terraform plan must pass |
| Use my own plans | The same checks on your plan files and `terragrunt.hcl` files, or on one pasted plan |

## Why it is built this way

- **Pairs are proven, not guessed by position.** Objects match on what they are, such as a queue name or a subnet range. A NAT gateway has no name, so the app follows its subnet. The limit: a type the app does not know becomes a question.
- **Look-alikes go to a person.** The app suggests an answer when another unit already uses one of them. It holds a pairing that contradicts that use, also when the `moved` block was already in your code. The limit: it must have the plan of the unit that uses the key.
- **A moved block does not stop a forced replacement.** The app names the argument that forces it, finds the unit's input behind it, and offers to keep the live value. The limit: a value set inside the module has none.
- **Mock values are not evidence.** Terragrunt fills in placeholders when an upstream output does not exist yet. The app names those inputs and waits for a plan on real outputs. The limit: an input built from several outputs is not named.
- **A prediction does not clear a unit.** A unit that needs a change waits for a second plan from Terraform. Change a choice, and the older plan no longer counts. The limit: a complete first plan that loses nothing and waits for no other unit is cleared as it is.

![A clean Terraform plan that is still refused, with the damage it would cause next](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/terraform-module-bump-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: choices and files] -->|JSON| A[FastAPI]
  P[Plan JSON] --> E[Estate: units and apply order]
  H[terragrunt.hcl] --> E
  A --> E --> M[Match: same live object] --> G[Gate: status and reasons]
  R[Second Terraform plan] --> G
  G --> K[Package: moved blocks, inputs, procedure]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Terragrunt files | python-hcl2 |
| Screen | HTML, CSS and JavaScript modules, no build step |
| Sample | Terraform, its AWS provider and Terragrunt, against the moto AWS emulator |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m uvicorn bumpdesk.main:app --port 8080
```

In a pipeline, `python -m bumpdesk <folder>` prints the moves. It ends with 0 when each unit is cleared, else with 1, or 2 for a file it cannot read.

## Technical details

- **Privacy:** uploaded files are read in memory and not kept. Attributes that Terraform marks as sensitive are not shown.
- **Data:** `estate/` holds both module versions and the units. `estate/record.py` applies the old version, plans the new one, and records the second plans with the app's own moves. Plans are trimmed, and the emulator's address is replaced.
- **Recorded, not live:** Terraform does not run in the demo. Choices without a recording stay closed.
- **Limits:** the list of arguments that force a replacement is kept by hand for 33 AWS types. A renamed object of another type becomes a question. References in nested blocks are not followed. Uploads stop at 6 MB, and at 10,000 comparisons in one unit.
- **Not included:** sign-in, running `apply`, and writing to a repository.
