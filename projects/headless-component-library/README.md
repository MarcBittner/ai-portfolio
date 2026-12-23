# headless-component-library

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://headless-component-library.demo.tanglement.ai

![page preview with two publish problems, the editor and the client note](docs/screenshot.png)

A web team builds marketing sites for several clients, and each client keeps its words and pictures in a different content system. This demo builds one set of page parts that works with two of them. It previews a page, stops it being published while something would hurt visitors, and writes the reason in words a client can act on. The product, pages and people are invented.

## Try it

1. Press **Reset sample data**. The status reads **2 problems block publishing**, and **Checks before publish** lists an empty image alt text and a button that says **Click here**.
2. Under **Content source** press **Contentful**. The preview does not change. The field names under **Edit Hero** change from `headline` to `fields.title`.
3. In **Image alt text (required)** type **Dashboard of paid and overdue invoices**. One problem is left.
4. Press **Edit CallToAction** and change **Button label (required)** to **Start a free trial**. The status reads **Ready to publish**. Press **Publish**.
5. Under **Preview width** press **Phone**, then tick **Long content test**. A very long heading and a missing image appear, and the checks and **Note for the client, in plain words** say what to fix.

## Why it is built this way

- Components receive the same typed props from either content system. Only a small adapter knows the field names, so adding a system does not touch a component.
- One list of props per component drives the editor, the checks, the field mapping and the library table, so the documentation cannot drift from the code.
- Missing content and vague buttons block publishing. Text that is too long only warns, because a designer may accept it.
- The long content test is a switch, so layout faults show up before an editor finds them on a live page.

## Technical details

- Next.js 15 (App Router), React 19, TypeScript, SCSS with a container query for the preview widths.
- `lib/sources.ts` holds the two adapters. The entry formats are modelled on Sanity and Contentful; no live CMS is connected.
- `lib/model.ts` defines the components, `lib/checks.ts` the publish checks and the client note.
- Edits live in the browser and are lost on reload. Publish only marks the page as published.
- Tests: Vitest covers both adapters, the checks and the note. CI also type-checks and builds.
- Not included: sign-in, a database, live preview from a CMS, automated visual or screen reader testing.

```sh
docker build -t headless-component-library . && docker run -p 8080:8080 headless-component-library
```
