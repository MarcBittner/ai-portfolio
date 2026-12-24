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

1. Press **Reset sample data**. The headline says that the module version plans to destroy 25 live objects. The unit `keys` is open and on hold: two encryption keys look the same in the plan.
2. Pick the wrong pair on purpose: choose `aws_kms_key.primary` for `this["database"]` and `aws_kms_key.secondary` for `this["queues"]`. Press **Re-plan keys, network**. Terraform reports no changes to live objects. The unit still stays on hold, and the page shows the next plan replacing a database.
3. Press **Use the suggested pairs**. The older plan no longer counts, and `keys` needs a new one.
4. Open `audit-db` and press **Keep storage_encrypted = false**. A rename alone would not save this database.
5. Press the **Re-plan** button three times, once for each group it names, until all 6 units may apply. Then press **Read the method of procedure**, or **Download the change** for the files.

## What it does

| Part | What it does |
|---|---|
| Headline | Counts the live objects the release would destroy, and how many are only renamed |
| Units | Every Terragrunt unit in apply order: *Hold*, *Re-plan needed*, *Waits* or *May apply* |
| Unit | Each old and new address, the reason they are the same object, and what a delete would cost |
| Questions | Objects that code cannot tell apart, with who uses each one today |
| Second plan | The checks that a new Terraform plan must pass before the unit is cleared |
| Use my own plans | The same checks on your plan files and `terragrunt.hcl` files, or on one pasted plan |

## Why it is built this way

- **Pairs are proven, not guessed by position.** Objects match on what they are, such as a queue name or a subnet range. A NAT gateway has no name, so the app follows its subnet, and then finds its public address through the gateway.
- **Look-alikes go to a person.** Two keys with the same settings stay a question. The app suggests an answer only when another unit already uses one of them, and it holds a pairing that contradicts that use.
- **A moved block is not a cure for everything.** Some arguments cannot change on a live object. The app names the argument, follows it back to the unit's input, and offers to keep the live value.
- **Mock values are not evidence.** Terragrunt fills in placeholders when an upstream output does not exist yet. The app names those inputs and waits for a plan on real outputs.
- **Only Terraform's second plan clears a unit.** The app's own prediction never does. Change a choice, and the older plan no longer counts, also for the units after it.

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
| Sample | Terraform 1.9.8, AWS provider 5.70.0, Terragrunt 0.67.16, against the moto AWS emulator |
| Tests | pytest |

## Run it

Needs Python 3.11.

```sh
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
python -m uvicorn bumpdesk.main:app --port 8080
```

In a pipeline, `python -m bumpdesk <folder>` prints the moves and ends with 1 while a unit is not cleared.

## Technical details

- **Privacy:** the server keeps nothing between requests. Uploaded files are read in memory. Values that Terraform marks as sensitive are not shown.
- **Data:** `estate/` holds both module versions and the units. `estate/record.py` applies the old version, plans the new one, and records the second plans with the app's own moves. It also plans the way back. Plans are trimmed, and the emulator's address is replaced.
- **Recorded, not live:** Terraform does not run in the demo. A combination of choices without a recording stays closed.
- **Tests:** pairs worked out by hand, wrong files, a stale plan, swapped keys, and a comparison of every prediction with what Terraform then planned.
- **Limits:** the list of arguments that force a replacement is kept by hand for 33 AWS types. Other types always become a question. References inside nested blocks are not followed. Uploads stop at 6 MB, and at 10,000 comparisons in one unit.
- **Not included:** sign-in, running `apply`, and writing to a repository.
