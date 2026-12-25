# Vet X-ray Desk for AI Preliminary Reads

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://vet-radiology-ai-case-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A veterinary clinic sends X-rays to a radiologist, and an AI writes a first read. A blurry
image or an AI "normal" on a very sick animal should not reach the clinic as fact. This app
picks the next step for each study and waits for a clinician to approve the message.

**Live demo: [vet-radiology-ai-case-desk.demo.tanglement.ai](https://vet-radiology-ai-case-desk.demo.tanglement.ai)**

All practices, animals and reads are invented. No message is delivered to anyone.

![A study with its AI read and the proposed next step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vet-radiology-ai-case-desk/docs/main.webp)

## Try it

1. Pick VR-4101, a dog with labored breathing, and press **Work this study**. The step is to page the on-call radiologist now.
2. Press **Try an overconfident message**. The checker blocks it with its reasons. Press **Restore draft**, then **Approve**.
3. Work VR-4107. The AI says normal, but the clinic note reports collapse, so a radiologist reads first.
4. Work VR-4105, image quality 41. The step is to ask the technician to repeat the views.
5. Work VR-4109 and press **Approve** with no reason. Publishing early is refused until a reason of 10 characters or more is written.

## What it does

| Part | What it does |
|---|---|
| Work this study | Shows the step, the evidence and a drafted message |
| Check message | Runs the checker on your edited text |
| Approve | Records the approval and the outcome |
| Practice | Switches between two practices and their studies |
| Audit log | The proposed steps and approvals on a study |

## How the AI is kept honest

- **Code picks the step, the model writes the message.** Species, image quality, confidence, the finding and words in the clinic note decide who is told what. The limit: the note is matched against a word list, so "struggling to breathe" is not caught.
- **A model draft is checked before use.** A template replaces a draft that lacks the reference number or uses a banned phrase. The limit: the checks are short lists, and wrong wording can pass.
- **A clinician approves.** The message is checked again on approval. The limit: there is no sign-in, so the clinician is whoever presses the button.
- **A study is actioned once.** The status changes only if it is still open. The limit: **Reset sample data** or a container restart reopens studies.

![An overconfident message blocked with its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/vet-radiology-ai-case-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Study and AI read] --> R[Rules pick the step]
  R --> D[Model draft]
  D --> C[Message checker]
  C -->|passes| H[Clinician approves]
  H --> A[Status and audit log in the database]
```

## Stack

| Layer | Choice |
|---|---|
| Front end | React and TypeScript, built with Vite |
| API | Python, Django, gunicorn |
| Database | Set by `DATABASE_URL`; a local file if unset |
| Model | Optional gateway set by `LLM_GATEWAY_URL` |

## Run it

Needs Python 3.11 or newer and Node. Run from this folder.

```bash
pip install -e ".[dev]"
cd web && npm install && npm run build && cd ..
PYTHONPATH=src python -m vetrad.boot
PYTHONPATH=src gunicorn vetrad.wsgi              # http://127.0.0.1:8000
pytest -q
PYTHONPATH=src python -m vetrad.evals              # regression checks
```

## Technical details

- **Rules.** Species other than dog and cat: the AI read is not for the vet. Image quality under 60: repeat the views. A normal read under 90% confidence, or with severe signs: radiologist first. Other reads under 70%: radiologist first.
- **Flagged findings from 70%.** A suspected pneumothorax or foreign body, or severe signs, pages the radiologist. Other findings are published as preliminary from 85%, and below that need a written reason.
- **Order of rules.** Species is checked before image quality.
- **Model.** Without a gateway, the built-in template is used and the page says so. With one, study details and the visitor's address are sent to it.
- **Practices.** Study requests name a practice in a header, and lookups are scoped to it. This stands in for sign-in.
- **Checks.** The eval runs hand-labelled cases for the rules and the checker. It does not measure model quality.
- **Not included.** Sign-in, real imaging transport and a real imaging model.
