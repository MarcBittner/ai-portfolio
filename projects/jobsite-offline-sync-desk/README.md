# Merging offline edits from a building site

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://jobsite-offline-sync-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)
![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Building crews update their task lists where there is often no signal. This app shows how
their edits can be merged when the phones reconnect, and when a person has to decide.

**Live demo: [jobsite-offline-sync-desk.demo.tanglement.ai](https://jobsite-offline-sync-desk.demo.tanglement.ai)**

The site, people and tasks are invented.

![Tasks in the cloud with one status edit held for a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/jobsite-offline-sync-desk/docs/main.webp)

## Try it

Visitors share the data. Step 1 resets it.

1. Press **1 · Go offline and edit**. A foreman's tablet and an electrician's old phone go offline with two edits waiting on each.
2. Press **2 · Foreman tablet reconnects**. Both edits land, and one is merged with an office change. The tablet then sends them again, and they are recognised as duplicates.
3. Press **3 · Old phone reconnects**. Under **Tasks in the cloud**, its "done" on task T-102 is held because the office marked it blocked. You can press **Keep cloud value** or **Take field value**.
4. Press **4 · Explain from the change log**. With no model set, the answer says the update was not lost and cites the changes.
5. Press **Rename assignee to assignee_id**. The change is blocked because old apps read `assignee`. Then press **6 · Run it** to sync 10,000 new tasks in pages.

## What it does

The app is one page.

| Part | What it does |
|---|---|
| Clients | Shows which devices are offline and what edits they hold |
| Reconnect log | Lists the latest events, newest at the top |
| Tasks in the cloud | The sample tasks, with any held edit |
| Support ticket | Explains a held edit on task T-102 from the change log |
| API change check | Tests four sample changes against a list of version 1 fields |
| Catch-up run | Adds 10,000 tasks and pulls them page by page |
| Labelled cases | Runs hand-labelled merge and API cases when the page loads |

## Why it is built this way

- **A resent edit is not applied twice.** Each edit carries an `op_id`, and the database has a unique index on it. The limit: a different edit that reuses an `op_id` is dropped as a duplicate, and Reset forgets the ids.
- **The old app cannot write priority or note.** Version 1 responses leave those fields out and show blocked as open. The limit: an old phone that has synced a blocked task and sends "open" back will unblock it.
- **A model may word the answer, and its citations are checked.** Code writes an answer from the change log. A model reply replaces it only if each number written straight after `#` is in the log for T-102 and, when there is a held edit, one of them is that edit. The limit: meaning is not checked, so a wrong reply with the right citations can be shown.

![The support ticket answered from the change log](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/jobsite-offline-sync-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> C[Rails controllers]
  A[API client v1 or v2] --> C
  C --> S[Sync and merge]
  S --> D[(SQLite)]
  C --> E[Explain from change log]
  E --> D
  E -.optional.-> M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby 3.3, Rails 8.1, server-rendered ERB |
| Data | SQLite through Active Record |
| Server | Puma |
| Model | A chat completions request, used if an endpoint is set |
| Tests | Minitest |

## Run it

Needs Ruby 3.3 and Bundler. Then open http://localhost:3000.

```bash
cd projects/jobsite-offline-sync-desk
bundle install
bundle exec rails test
bin/rails db:schema:load db:seed
bin/rails server
```

To try a model, set `LLM_GATEWAY_URL` to the address of an endpoint that serves
`/v1/chat/completions`. The app sends it no API key and no model name.

## Technical details

- **Privacy:** there is no sign-in. Anyone who can reach the app can push edits through the API. A model call sends the change history of task T-102 and the visitor's network address.
- **API:** `GET /api/v1/sync?cursor=0` and `POST /api/v1/ops`, with the same paths under `v2`. A pull returns at most 500 tasks.
- **Catching up:** a pull asks for tasks numbered after the client's cursor. A write takes the highest number in the tasks table plus one.
- **Input:** field values are cut to 200 characters. Version 1 writes are limited to title, status and assignee.
- **Held edits:** a person's choice is logged on the page but not in the change log, so the rule-written answer still says the edit is held.
- **Model replies:** a very long reply that passes the citation check makes the page return an error.
- **Not included:** sign-in, a real mobile app, photo or file sync.
