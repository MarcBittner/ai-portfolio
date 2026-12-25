# Tanglement.ai: a design and teaser site for choosing a language model on the user's side

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Next.js](https://img.shields.io/badge/Next.js-black?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)

Teams that use several language model providers want to pick one per request. Tanglement is a design for doing that choice inside the user's
own app. This folder holds the written design, a teaser website and a small file encryption tool.

The network itself is not in this folder. The figures and quotes on the teaser site are invented.

![The top of the teaser site with its waitlist form](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tanglement-showcase/docs/main.webp)

## Try it

1. Start it as in Run it, and open the address shown.
2. Press **Problem**, **Solution**, **Features** or **FAQ** in the top bar of a wide screen to jump to that part.
3. Type an email address under the headline and press **Join Waitlist**. Without a database, the form says it failed to join.
4. Press **Python** or **Go** to switch the code samples. The library they import is not in this folder.
5. Under "Frequently Asked Questions", press **How much can I save?** to open the answer.

## What it does

The website is one page. The folder has these parts.

- **Written design:** `docs/spec` covers the system, routing, security, protocols, testing and a development plan.
- **Teaser site:** `demo-site` is a landing page with a waitlist form, code samples, a metrics panel and questions.
- **git-encrypt:** `code/git-encrypt` is a Go command that encrypts and decrypts files in a repository with a key.
- **Pitch deck:** the slides as PDF and PowerPoint.

## Why it is built this way

- **The site's numbers are stand-ins.** The metrics panel uses values written into the code, and the browser raises one of them. The limit: the quotes, uptime and compliance lines on the page are draft copy, not facts.
- **The waitlist checks the address on the server.** A badly formed email is refused before anything is stored. The limit: there is no rate limit in the route.
- **The file tool has no outside dependency.** It uses the Go standard library. The limit: with an EC key, or a larger file, it mixes the data with a repeating 32 byte key and does not check the data for changes. Do not rely on it for secrets.

![The metrics panel of the teaser site, filled with simulated values](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/tanglement-showcase/docs/after.webp)

## Architecture

This is the site as the code has it, beside the other parts.

```mermaid
flowchart LR
  B[Browser] --> N[Next.js page]
  B -->|email| W[Waitlist route]
  W --> D[(PostgreSQL through Prisma)]
  W --> M[Email services, if keys are set]
  S[Written design] -.->|not built here| R[Routing network]
  G[git-encrypt] --> F[Repository files]
```

## Stack

| Layer | Choice |
|---|---|
| Site | TypeScript, Next.js, React, Tailwind CSS |
| Data | PostgreSQL through Prisma, for the waitlist |
| Tool | Go, standard library |
| Design | Written documents in `docs/spec` |

## Run it

Needs Node and npm. Run from this folder.

```bash
cd demo-site
npm install --no-package-lock
npm run dev   # http://localhost:3000
```

To store waitlist entries, set `DATABASE_URL` to a PostgreSQL database and create its table with Prisma first.

## Technical details

- **Privacy:** the waitlist stores the email address along with details such as the form's source, browser user agent and referring page. With the email services configured, the address is also sent to them.
- **Limits:** the site has no tests.
- **Using git-encrypt:** it takes `--key` and `--operation` with encrypt or decrypt. It works on the current folder, so try it on a copy.
- **CI:** `ci.sh` vets the Go tool and type checks the site.
- **Not included:** the routing library, the peer network and any production code.
