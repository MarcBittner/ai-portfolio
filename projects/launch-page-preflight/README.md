# Launch page preflight

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://launch-page-preflight-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)](https://developer.mozilla.org/docs/Web/JavaScript)
[![Node.js](https://img.shields.io/badge/Node.js-339933?logo=nodedotjs&logoColor=white)](https://nodejs.org/)

A web team is about to publish a product launch page. It looks fine, but one sign-up field
never reaches the sales system and the form is not tracked. This demo finds such faults,
proposes fixes a person applies, and holds publishing until a test sign-up passes.

**Live demo: [launch-page-preflight-demo.tanglement.dev](https://launch-page-preflight-demo.tanglement.dev)**

The pages, product and people are invented.

![A launch page with five failing checks and its preview](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-page-preflight/docs/main.webp)

## Try it

1. Press **Reset sample data**. The status reads 5 blockers and the failing checks are listed first under **Pre-launch QA**.
2. Press **Send test lead**. The receipt shows that Job role was dropped and no analytics event fired.
3. On each failing row press **Suggest fix**, read the before and after, then **Apply fix**.
4. Press **Send test lead** again. The receipt says every field arrived.
5. Press **Publish**, then **Open live page**. Press **Phone** to see the narrow preview.

## What it does

| Part | What it does |
|---|---|
| Pre-launch QA | Checks for search text, headings, image text, call button contrast, links, tracking and form fields |
| Test lead receipt | What was sent, fields left unmapped and which event fired |
| Preview | The page, with buttons to change its width |
| Content and components | Edit content, button settings, event names and field mapping |
| Page | A launch page and an event sign-up page |

## How the AI is kept honest

A model is optional, and drafts two things: the meta description and the image text.

- **A model draft has to pass the check's own rule.** Otherwise a plain rule writes it, and the screen says which did. Limit: the rule does not judge whether the text is true.
- **A suggestion waits for a person.** The page shows the old and new value, and nothing changes until **Apply fix** is pressed. Limit: the server's edit route also takes a value sent to it directly.
- **Publishing needs a clean test.** The server refuses to publish while a check fails or before a test lead has passed. Limit: the lead is simulated, and two form fields mapped to one name can still pass.
- **An edit cancels the test result.** Changing page content through the server unpublishes the page and clears the test result. Limit: it applies to the page edited.
- **Checks read the content directly.** The page body is a list of components with named settings. Limit: the components cannot be added or reordered here.

![The test lead receipt after every fix is applied](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/launch-page-preflight/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> S[Node HTTP server]
  S --> P[(Pages in memory)]
  S --> C[Checks and fixes]
  S --> L[Test lead]
  C -.optional.-> M[Model service]
  S --> R[Rendered page]
  R --> B
```

## Stack

| Layer | Choice |
|---|---|
| App | JavaScript, Node's HTTP server, plain HTML and CSS |
| Data | Two sample pages in memory |
| AI | A chat completions service, if one is set |
| Tests | Node's test runner |
| Packaging | Docker, one container |

## Run it

Needs Node 20 or newer and npm.

```bash
npm test
npm start            # http://localhost:8080
```

For model drafts, set `LLM_GATEWAY_URL` to the base address that ends before `/chat/completions`, with `LLM_GATEWAY_KEY` and `LLM_MODEL` if the service needs them. A draft that takes more than 8 seconds is replaced by the rule's.

## Technical details

- **Contrast:** the call button's colors are checked with the WCAG formula against 4.5 to 1.
- **Test lead:** it mirrors the shape of a web-to-lead post. It passes when something is mapped to email, no field is left unmapped and the form's event is named.
- **Published pages:** served at `/p/<page>` while published.
- **Shared data:** all visitors see the same pages, and a restart or **Reset sample data** restores them.
- **Tests:** they cover the planted faults and fixes, dropped fields, contrast, escaping, the draft fallback and the publish gate over HTTP.
- **Not included:** sign-in, storage and a real content system.
