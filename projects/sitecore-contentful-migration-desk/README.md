# Sitecore to Contentful Migration Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://sitecore-contentful-migration-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)

A team moving a website from one content system to another must move the content and the
parts that show it without losing anything. This app converts a sample Sitecore export
into Contentful models and entries, lists what would break, and compares pages before and
after.

**Live demo: [sitecore-contentful-migration-desk-demo.tanglement.dev](https://sitecore-contentful-migration-desk-demo.tanglement.dev)**

The site and its content are invented.

![Dry run with failing checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sitecore-contentful-migration-desk/docs/main.webp)

## Try it

1. Press **Reset**. The **Dry run** tab shows 1 of 6 checks passing and 2 of 6 pages matching.
2. In **Choose a type** pick **Short text**. In **Point the link at…** pick **Claims guide**. Type a short description of the ski picture and press **Save alt text**. Press each **Use en-US as fallback** button. All checks pass and all pages match.
3. Open **Field mapping** and set the Theme field of Promo Card to **Leave out**. Open **Dry run**: the last check fails on styling classes. Set the field back to **Short text**.
4. Open **Compare pages** and pick the winter sports cover page in en-US. The Sitecore components are on one side and the Contentful components on the other.
5. Open **Import** and press **Import into environment**, wait for the run to be listed, then press it again. The first run creates 12 records, the second changes none. **Download import file** saves the same content as JSON.

## Screens

| Screen | What it does |
|---|---|
| Dry run | Six checks with the problems found, and choices for those a person can decide |
| Field mapping | The Contentful type for each Sitecore field, and the models that result |
| Compare pages | Sitecore and Contentful components side by side, with a summary of differences |
| Import | A stand-in import that counts records created, updated and unchanged |

![The two component sets side by side](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/sitecore-contentful-migration-desk/docs/after.webp)

## Why it is built this way

- **Pages are compared by rendering both component sets.** A lost link or class shows up even when the fields were copied. The limit: it compares headings, links, alt text, classes and text, not pixels.
- **Record ids come from the source.** A second run of the same content creates no duplicates. The limit: the import is a stand-in held in the browser tab.
- **A person decides what the source does not settle.** That covers a choice list, a dead link, missing alt text and a missing French version. The limit: nothing judges what the alt text says.
- **The server refuses an import while a check fails.** It runs the checks again on the decisions it receives. The limit: it has no sign-in, so it trusts whoever sends the decisions.

## Architecture

```mermaid
flowchart LR
  E[Sample Sitecore export] --> T[Mapping and conversion]
  D[Your decisions] --> T
  T --> C[Checks and page comparison]
  C --> B[Browser screens]
  C --> I[Import and JSON file]
```

## Stack

| Part | Used |
|---|---|
| Browser | React 18, built with Vite |
| Server | Node HTTP server |
| Rich text | `@contentful/rich-text-types` and `@contentful/rich-text-react-renderer` |
| HTML reading | node-html-parser |
| Tests | Vitest |

## Run it

Tested with Node 22.

```sh
cd projects/sitecore-contentful-migration-desk
npm ci
npm test
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **State:** your decisions and a fingerprint of each imported record live in the browser tab. The server keeps none.
- **Code:** `src/source` holds the export, `src/migrate` the conversion and checks, `src/render` both component sets and the comparison.
- **Tests:** rich text conversion, the planted faults, the page comparison, repeat imports and the API.
- **Not included:** a real Contentful space or Sitecore instance, media upload and publishing. The import file has not been loaded into a space, and its media addresses are placeholders.
