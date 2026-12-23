# kids-app-change-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://kids-app-change-review-demo.tanglement.dev

![change queue with one blocked change open](docs/screenshot.png)

A manager of a team that builds a chess learning app for children now gets much of the code from AI agents. Some of it sends a child's email to classmates, lets an adult message a child, or breaks the phone apps. This screen checks each change before release, says why it is stopped, and turns what it caught into instructions for the agents. All changes, code and names are invented.

## Try it

1. Open the page. The header reads **1 of 6 ready to ship** and **CH-101** is open and **Blocked** for three reasons.
2. Press **Apply suggested fix**. The private fields leave the PHP, a test is added, and one reason remains: no engineer has put their name to it.
3. Under **Engineer who reviewed it**, choose **Backend lead**. The change turns **Ready to ship** and the header reads **2 of 6**.
4. Open **CH-102**. The iPhone and Android apps still read a field the server renamed. Open the **Progress.swift** tab, change `let rating` to `let puzzle_rating` and press **Run checks**. Only the Android fault remains.
5. Scroll to **Add to the coding agents' instructions** to see what the team should tell its agents, most often needed first. **Reset queue** starts over.

## Why it is built this way

- The checks read the code that is on screen. Edit it and the result changes; nothing is scripted per change.
- PHP is read with the language's own tokenizer, so a field named in a comment or a string does not count as code.
- Fixed rules decide, not a language model. A release gate has to give the same answer twice.
- Agent work needs a test and a named engineer. The tool cannot judge a person's care, only whether someone took it on.

## Technical details

- PHP 8.3 and Symfony 7 (`MicroKernelTrait`), arranged as domain, application and infrastructure. Each rule is one class.
- Vue 3 and TypeScript, built with Vite.
- API: `GET /api/changes`, `POST /api/review`, `GET /health`. Nothing is stored; each visitor's edits stay in their browser.
- The PHP, TypeScript, Swift and Kotlin in the queue are samples that are read, never run.
- Tests: PHPUnit runs every sample as written and with its fix, plus the tokenizer and the API; Vitest covers the queue logic; PHPStan level 6. All run in CI.
- The client checks match text patterns, so they suit small model files, not whole apps. The server check covers array keys in a `...Response` class.
- Not included: a database, sign-in, a connection to a code host, running the changes' own tests.

```sh
docker build -t kids-app-change-review . && docker run -p 8080:8080 kids-app-change-review
```
