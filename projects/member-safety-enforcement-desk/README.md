# Member Safety Enforcement Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://member-safety-enforcement-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)
![Symfony](https://img.shields.io/badge/Symfony-000000?logo=symfony&logoColor=white)
![React](https://img.shields.io/badge/React-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)

The safety team of an online chess community can fail two ways: harm slips through, or a
genuine player is punished by mistake. This app ranks reports, says why each was flagged,
lets the right role act, and lets a senior role reverse an action.

**Live demo: [member-safety-enforcement-desk-demo.tanglement.dev](https://member-safety-enforcement-desk-demo.tanglement.dev)**

All members, messages and past cases are invented.

![The review queue with a child safety case open and its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-safety-enforcement-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Child safety #101 is open, scored 95%, with its reasons. Messaging is already held, waiting for a person.
2. Set **Action** to **Close account**, fill **Reason for the next reviewer** and press **Record decision**. A support agent is refused. Switch **You are signed in as** to **Safety lead**, press **Record decision** again, then **Draft notice to member**.
3. Open Harassment #102, choose **Mute chat for 24 hours**, give a reason and press **Record decision**. The chat rows of blitz_ollie turn off. Fill **Reason for reversing** and press **Reverse**: they return.
4. Press **Threshold check**. At 45% two genuine players are restricted by mistake. Drag the slider to 80% and see what is missed.
5. Press **Audit log** to read the steps and whether the log still verifies.

## Screens

| Screen | What it does |
|---|---|
| Review queue | Cases with score, reasons, decision, the member's features and a deletion plan |
| Threshold check | Replays eight labelled past cases for harassment, spam or child safety at the score you choose |
| Audit log | The latest entries, who did what, and whether the chain verifies |

## How the AI is kept honest

- **A model may reword the notice, and code checks the draft.** It must hold the outcome phrase and "appeal", stay within 600 characters, not contain another member's handle, and avoid "reported you", "report from" and "police". Otherwise a fixed template is shown. The limit: added facts in other words would pass.
- **The system holds and a person decides.** On its own it only mutes chat or turns off messaging. The limit: holds are set when the sample cases are loaded, since the app takes in no new reports.
- **The server works out what a member can do.** It uses age, age check, trust level and the actions in force. The limit: the role is picked on the page and trusted, and there are no mobile apps here.
- **Each audit entry carries a hash that covers the one before.** Changing an entry's time, actor, event, subject or detail fails the check. The limit: cutting the newest entries, or rewriting the whole chain, would pass.

![The threshold check showing what a higher score would miss](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/member-safety-enforcement-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React screen] --> A[Symfony API]
  A --> D[Desk]
  D --> R[Policy and permissions]
  A -->|sample data and replay| K[Rule scorer]
  D --> S[(pdo_sqlite database)]
  A --> N[Notice check]
  N -->|optional| M[Model endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| API | PHP, Symfony |
| Data | `pdo_sqlite` with prepared statements |
| Screen | React and TypeScript, built with Vite |
| Scoring | A set of rules with weights on message text and account facts, in place of a trained model |
| Tests | PHPUnit, PHPStan, Vitest and a type check |

## Run it

Needs PHP 8.3 with the `pdo_sqlite`, `mbstring` and XML extensions, Composer and Node. Run these from `projects/member-safety-enforcement-desk`, then open http://localhost:8080.

```bash
bash -c 'composer install'
bash -c 'vendor/bin/phpunit'
cd web && npm ci && npm run build && cd ..
bash -c 'php -S localhost:8080 -t public public/index.php'
```

To use a model, set `LLM_GATEWAY_URL` to the address of a chat completions service before the last command.

## Technical details

- **Roles:** closing an account needs a safety lead. Reversing needs a specialist or lead, and reversing a closure needs a lead. Dismissing a child safety case needs a specialist or lead.
- **Decisions:** each runs under a database write lock, and an empty reason is refused.
- **Scores:** each signal has a weight and they combine into one score. The reasons on screen are those signals.
- **Deletion:** the app shows what would happen to each store and records the request. It does not erase data.
- **State:** one database shared by all visitors.
- **Tests:** PHPUnit drives the API for roles, reversal, age checks, deletion holds and the hash check, and tests the threshold replay directly.
- **Not included:** real sign-in, a trained classifier, mobile apps and a real age check provider.
