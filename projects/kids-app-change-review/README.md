# Kids app change review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://kids-app-change-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![PHP](https://img.shields.io/badge/PHP-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![Symfony](https://img.shields.io/badge/Symfony-000000?logo=symfony&logoColor=white)](https://symfony.com/)
[![Vue](https://img.shields.io/badge/Vue-4FC08D?logo=vuedotjs&logoColor=white)](https://vuejs.org/)

A team building a chess learning app for children gets much of its code from AI agents.
Some changes can send a child's email to classmates or break the phone apps. This screen
checks each change before release, says why it is stopped, and lists what to tell the agents.

**Live demo: [kids-app-change-review.demo.tanglement.ai](https://kids-app-change-review.demo.tanglement.ai)**

The changes, the code and the names are invented.

![The change queue with a blocked change open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kids-app-change-review/docs/main.webp)

## Try it

1. Open the page. The header reads "1 of 6 ready to ship" and CH-101 is Blocked for three reasons.
2. Press **Apply suggested fix**. The private fields leave the PHP, a test is added, and one reason remains: no engineer has put their name to it.
3. Under **Engineer who reviewed it**, choose **Backend lead**. The change turns Ready to ship and the header reads "2 of 6".
4. Open CH-102. In the Progress.swift tab, rename the field rating to puzzle_rating and press **Run checks**. Only the Android fault remains.
5. Read **Add to the coding agents' instructions** further down. **Reset queue** starts over.

## What it does

| Part | What it does |
|---|---|
| Change queue | Six sample changes with their verdicts |
| Change view | The request, the files as editable text, the findings and each check |
| Add to the coding agents' instructions | Advice taken from the findings, the most often needed first |
| Reset queue | Restores the samples |

## Why it is built this way

- **The checks read the code on screen.** Edit a file, run the checks, and the result follows the new text. The checks look for set patterns, so a fault written another way passes.
- **PHP is tokenized where it counts fields and calls.** A field named only in a comment or a plain string is not taken for a returned field. Some checks, such as the one for typed text, start from a plain text match.
- **Fixed rules decide, not a language model.** The same request gets the same verdict.
- **Agent work needs a test file and a named reviewer.** A test file is one whose path contains `tests/` or ends in `Test.php`. Without a test file or a reviewer name the change is blocked. The tool does not run the test or confirm who the person is.

![The rename change with a phone app still reading the old field](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kids-app-change-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Vue screen] -->|edited files| A[Symfony controller]
  A --> R[ReviewChange]
  R --> K[Rules, one class each]
  K --> T[PHP tokenizer]
  A --> S[(Sample changes on disk)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | PHP, Symfony with `MicroKernelTrait` |
| Screen | Vue, TypeScript, Vite |
| Tests | PHPUnit and PHPStan for the server, Vitest for the queue logic |

## Run it

Needs Docker.

```bash
cd projects/kids-app-change-review
docker build -t kids-app-change-review .
docker run -p 8080:8080 kids-app-change-review
```

Then open http://localhost:8080 in a browser. Without Docker, use PHP 8.3 or newer, Composer and Node.js: run `composer install`, run `npm ci` and `npm run build` in `web`, then start PHP's built-in web server with `public` as its root and `public/index.php` as the router.

## Technical details

- **Checks:** child data on shared screens, unfiltered text to a child, third-party tracking, classroom access, SQL built from input, phone and web fields against the server, and the standard for agent work.
- **Shared screens:** the child data check looks only at PHP files whose path contains Classroom, Leaderboard, PublicProfile, Club or Tournament, capitals included.
- **Samples:** the PHP, TypeScript, Swift and Kotlin are read as text and not run.
- **Routes:** `GET /`, `GET /api/changes`, `POST /api/review` and `GET /health`. A review takes up to 12 files in a request of up to 60,000 bytes.
- **Privacy:** there is no sign-in and nothing is saved on the server.
- **Not included:** a database, a link to a code host, or running the changes' own tests.
