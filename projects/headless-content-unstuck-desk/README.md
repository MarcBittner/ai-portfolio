# headless-content-unstuck-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://headless-content-unstuck-desk-demo.tanglement.dev

![a developer question, their settings and the broken page](docs/screenshot.png)

Developers who build a website on a headless CMS get stuck in the same few places: a new page is missing, linked posts show up as IDs, a block vanishes with no error. This demo lets you take six such questions, reproduce each one, fix it, and answer the person with a code sample. The coffee company, the developers and the content are invented.

## Try it

1. Open the page. **New page is a 404 on my preview site** is selected and **What their visitors see** shows 404, marked **Still broken**.
2. Set **Access token** to `preview` and **version** to `draft`, then press **Run their page**. The Winter menu appears, marked **Fixed**.
3. Press **Draft reply with AI**. You get a short answer to the developer, with a note saying what wrote it, above a Next.js code sample.
4. Open **The testimonial block just disappears**. Set **Component map key** to `testimonial` and press **Run their page**. The missing quote appears.
5. Open **Post authors are still IDs after resolving**. Set **Author lookup** to `second request (by_uuids)` and press **Run their page**. Author names appear, and **What to write or report next** gains a product gap.

## Why it is built this way

- The page is rendered from real responses of a REST API in the same app, so a wrong setting breaks it the way it would break a real site.
- A question counts as fixed only when the rendered page shows what the developer asked for.
- A language model may write the reply, and code checks it: the real fix is named, and no link or code is made up. If the check fails or no model answers, a written template is used and the screen says so.
- The last question has no setting that solves it inside the API. It ends as a workaround plus a written gap for the product team.

## Technical details

- Next.js 15 (App Router), React 19, TypeScript.
- API: `GET /api/cdn/stories/{slug}` and `GET /api/cdn/stories?by_uuids=`, with `token`, `version`, `resolve_relations`, `language` and `cv`. Demo tokens: `demo-public-token`, `demo-preview-token`.
- Content is held in memory and is read only, so visitors cannot affect each other.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Tests (Vitest): every question starts broken and passes after its fix, the API's token and relation rules, and the reply check.
- Not included: an editor, sign-in, a real CMS.

```sh
docker build -t content-desk . && docker run -p 8080:8080 content-desk
```
